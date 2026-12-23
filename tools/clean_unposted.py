"""Moves everything that was never posted into the 'trash' folder. Nothing is deleted for good.

Run inside the oddlambda-content-engine folder:   .venv\\Scripts\\python.exe tools/clean_unposted.py
Stays untouched: posts that are on your page, content packs, settings, brand files and the program itself."""
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    try: s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
ROOT = Path.cwd()
KEEP = {"lando-norris"}          # the F1 reel: it is live on Instagram, but the Studio has no record of it
if not (ROOT / "engine").is_dir() or not (ROOT / "packages").is_dir(): sys.exit("Run this inside the oddlambda-content-engine folder.")


def load(p):
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return None


def name(p, d): return (d or {}).get("project") or (d or {}).get("name") or p.name


live, packs, pk, fix = set(KEEP), set(), [], []
for f in sorted((ROOT / "packages").glob("*/manifest.json")):
    m = load(f)
    if m is None: print("Skipped, can't be read:", f.parent.name); live.add(f.parent.name[11:]); continue
    if m.get("pack"): packs.add(m.get("slug")); continue
    pub = m.get("published") or {}
    if any(v.get("ok") for v in pub.values()):
        live.add(m.get("slug"))
        gone = [i["id"] for i in m.get("items", []) if not (pub.get(i["id"]) or {}).get("ok")]
        if gone: fix.append((f, gone))
    else: pk.append((f.parent, name(f.parent, m)))
pj = [(f.parent, name(f.parent, load(f))) for f in sorted((ROOT / "projects").glob("*/project.json")) if f.parent.name not in live | packs]

print("\nNEVER POSTED: these go to the trash folder")
for d, n in pk: print(f"  package  {n}   ({d.name})")
for d, n in pj: print(f"  project  {n}   ({d.name})")
print("\nPOSTED: these stay"); print("  " + "\n  ".join(sorted(x for x in live if x)))
n = sum(len(g) for _, g in fix)
if n: print(f"\nAlso clears {n} failed or never-sent versions inside posted packages (the red box on Home).")
if not pk and not pj and not n: sys.exit("\nNothing to clean.")
if input("\nType YES to continue: ").strip().upper() != "YES": sys.exit("Stopped. Nothing was changed.")

bin_ = ROOT / "trash" / f"unposted-{dt.datetime.now():%Y-%m-%d-%H%M%S}"
for kind, lst in (("packages", pk), ("projects", pj)):
    for d, title in lst:
        (bin_ / kind).mkdir(parents=True, exist_ok=True)
        try: shutil.move(str(d), str(bin_ / kind / d.name)); print("moved", kind[:-1], title)
        except Exception as ex: print("COULD NOT MOVE", d.name, "- close the Studio and run this again.", ex)
for f, gone in fix:
    (bin_ / "manifests").mkdir(parents=True, exist_ok=True); shutil.copyfile(f, bin_ / "manifests" / f"{f.parent.name}.json")
    m = load(f); m["items"] = [i for i in m["items"] if i["id"] not in gone]
    for g in gone: (m.get("published") or {}).pop(g, None)
    f.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nDone. Everything is in {bin_}")
print("To bring something back, move its folder from there to packages or projects.")
