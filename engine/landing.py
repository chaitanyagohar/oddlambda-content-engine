"""Offer / campaign landing page, generated next to the package (packages/<pkg>/landing/index.html).

Static and self-contained: offer, live countdown, what's included, recent work, the reel, and a WhatsApp button whose
pre-filled message carries the traffic source (?src=ig-reel etc.), so every enquiry tells you which post brought it.
Host it with `engine host` (Vercel) and put the link in your bio / link sticker.
"""
from __future__ import annotations

import html
import shutil
import urllib.parse
from pathlib import Path

from .util import BRANDS, load


def build(pdir: Path, pkg: Path) -> Path:
    pj = load(pdir / "project.json")
    brand = load(BRANDS / pj.get("brand", "oddlambda") / "brand.json")
    o = pj.get("offer", {})
    pal = {"ink": "#111111", "paper": "#F6F4EF", "accent": "#E3202C", "accent2": "#7E0A12", **pj.get("style", {}).get("palette", {})}
    out = pkg / "landing"; out.mkdir(parents=True, exist_ok=True)
    e = lambda s: html.escape(str(s or ""))
    md = lambda s: e(s).replace("^", "").replace("*", "").replace("~", "").replace("_", "")
    # assets
    work = []
    for i, p in enumerate(sorted((pdir / "assets").glob("portfolio-*"))[:6]):
        shutil.copy(p, out / p.name); work.append(p.name)
    reel = None
    for cand in ("reel-short.mp4", "reel.mp4"):
        if (pkg / cand).exists(): shutil.copy(pkg / cand, out / cand); reel = cand; break
    for logo in ("mark.png", "word-dark.png"):
        src = BRANDS / pj.get("brand", "oddlambda") / logo
        if src.exists(): shutil.copy(src, out / logo)
    wa_num = "".join(ch for ch in brand.get("contact", {}).get("whatsapp", "") if ch.isdigit())
    base_msg = f"Hi {brand.get('name', 'OddLambda')}! I'm interested in the {o.get('name', 'offer')}."
    head = " ".join(md(x) for x in (o.get("headline") or [o.get("name", "Offer")]))
    cur = o.get("currency", "₹")
    import datetime as _dt
    try: d0 = _dt.date.fromisoformat(o.get("ends", "")); ends_txt = f"{d0.day} {d0.strftime('%b %Y')}"
    except ValueError: ends_txt = o.get("ends", "")
    inc = "".join(f"<li>{md(x)}</li>" for x in o.get("includes", []))
    work_html = "".join(f'<img src="{w}" alt="Website built by {e(brand.get("name"))}" loading="lazy">' for w in work)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(o.get('name', 'Offer'))} · {e(brand.get('name'))}</title><meta name="description" content="{e(o.get('name'))}: {e(cur)}{e(o.get('price'))}. {e(o.get('terms'))}">
<meta property="og:title" content="{e(o.get('name'))} · {e(brand.get('name'))}"><meta property="og:description" content="{e(head)}">
<style>
:root{{--ink:{pal['ink']};--paper:{pal['paper']};--acc:{pal['accent']};--acc2:{pal['accent2']}}}
*{{box-sizing:border-box}}body{{margin:0;font:17px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--paper);color:var(--ink)}}
.wrap{{max-width:1080px;margin:0 auto;padding:0 max(18px,env(safe-area-inset-left))}}
header{{display:flex;justify-content:space-between;align-items:center;padding:18px 0}}header img{{height:34px}}
.hero{{background:var(--ink);color:var(--paper);border-radius:28px;padding:clamp(28px,6vw,64px);margin-top:8px}}
.kick{{text-transform:uppercase;letter-spacing:.14em;font-size:13px;opacity:.75}}
h1{{font-size:clamp(38px,7vw,78px);line-height:1;margin:.3em 0 .4em;letter-spacing:-.03em}}
.price{{display:flex;gap:18px;align-items:flex-end;flex-wrap:wrap}}.was{{text-decoration:line-through;opacity:.6;font-size:24px}}.now{{font-size:clamp(46px,9vw,92px);font-weight:900;color:var(--acc);line-height:.9}}
.note{{opacity:.7}}.cd{{display:flex;gap:10px;margin:26px 0 8px}}.cd div{{background:rgba(255,255,255,.08);border-radius:14px;padding:10px 14px;text-align:center;min-width:72px}}.cd b{{font-size:30px;display:block}}
.btn{{display:inline-flex;align-items:center;gap:10px;background:#25D366;color:#fff;font-weight:800;border-radius:999px;padding:16px 26px;text-decoration:none;font-size:18px;margin-top:18px}}
section{{margin:56px 0}}h2{{font-size:clamp(26px,4vw,40px);letter-spacing:-.02em;margin:0 0 18px}}
ul.inc{{list-style:none;padding:0;display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}}ul.inc li{{background:#fff;border-radius:16px;padding:16px 18px;font-weight:600}}ul.inc li:before{{content:"✓  ";color:var(--acc)}}
.work{{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}}.work img{{width:100%;max-height:560px;object-fit:cover;object-position:top;border-radius:16px;display:block}}
video{{width:min(360px,100%);border-radius:22px;display:block;margin:auto;background:#000}}
form{{display:grid;gap:12px;max-width:520px}}input,textarea{{font:inherit;padding:14px 16px;border-radius:12px;border:1px solid #ccc;background:#fff}}
.terms{{font-size:14px;opacity:.7}}footer{{padding:40px 0;opacity:.7;font-size:14px}}
</style></head><body><div class="wrap">
<header><img src="word-dark.png" alt="{e(brand.get('name'))}" onerror="this.replaceWith(document.createTextNode('{e(brand.get('name'))}'))"><a href="#enquire">Enquire</a></header>
<div class="hero"><div class="kick">{e(o.get('name'))}</div><h1>{head}</h1>
<div class="price">{f'<span class="was">{e(cur)}{e(o.get("original"))}</span>' if o.get('original') else ''}<span class="now">{e(cur)}{e(o.get('price'))}</span><span class="note">{e(o.get('note'))}</span></div>
<div class="cd" id="cd" data-end="{e(o.get('ends'))}T23:59:59+05:30"><div><b id="d">–</b>days</div><div><b id="h">–</b>hours</div><div><b id="m">–</b>mins</div></div>
<a class="btn wa" href="#" data-msg="{e(base_msg)}">💬 Chat on WhatsApp</a></div>
<section><h2>What's included</h2><ul class="inc">{inc}</ul><p class="terms">{e(o.get('terms'))} Offer ends {e(ends_txt)}.</p></section>
{f'<section><h2>See it in motion</h2><video src="{reel}" controls playsinline muted loop></video></section>' if reel else ''}
{f'<section><h2>Recent work</h2><div class="work">{work_html}</div></section>' if work else ''}
<section id="enquire"><h2>Tell us about your business</h2><form id="f"><input id="n" placeholder="Your name" required><input id="b" placeholder="Business name"><textarea id="q" rows="3" placeholder="What do you need?"></textarea><button class="btn" type="submit">Send on WhatsApp</button></form></section>
<footer>{e(brand.get('name'))} · {e(brand.get('tagline'))} · {e(brand.get('website'))}</footer></div>
<script>
const P=new URLSearchParams(location.search),SRC=P.get('src')||P.get('utm_source')||'direct',NUM='{wa_num}';
const wa=t=>`https://wa.me/${{NUM}}?text=${{encodeURIComponent(t+' (via '+SRC+')')}}`;
document.querySelectorAll('a.wa').forEach(a=>{{a.href=wa(a.dataset.msg);a.target='_blank';a.rel='noopener'}});
document.getElementById('f').addEventListener('submit',ev=>{{ev.preventDefault();const t=`{e(base_msg)}\\nName: ${{n.value}}\\nBusiness: ${{b.value}}\\n${{q.value}}`;window.open(wa(t),'_blank')}});
const end=new Date(document.getElementById('cd').dataset.end);function tick(){{let s=Math.max(0,(end-new Date())/1000);d.textContent=Math.floor(s/86400);h.textContent=Math.floor(s%86400/3600);m.textContent=Math.floor(s%3600/60)}}tick();setInterval(tick,30000);
</script></body></html>"""
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"
