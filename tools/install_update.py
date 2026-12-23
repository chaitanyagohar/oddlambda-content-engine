"""Installs an update from the _update folder: back up, check, copy, test, then join with GitHub. Never deletes your files."""
import datetime as dt, hashlib, json, os, shutil, socket, subprocess, sys, zipfile
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    try: s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
UP = Path(__file__).resolve().parent; ROOT = UP.parent; NEW = UP / "files"
INFO = json.loads((UP / "known.json").read_text(encoding="utf-8"))
STAMP = f"{dt.datetime.now():%Y-%m-%d-%H%M%S}"
SKIP = {".venv", "venv", ".git", "node_modules", "__pycache__", "build", "trash", "_update", "prospects"}
SMALL = {".py", ".js", ".mjs", ".cjs", ".json", ".html", ".css", ".md", ".txt", ".yml", ".yaml", ".bat", ".ps1", ".toml", ".sql", ".svg"}


def stop(msg): print("\nSTOPPED: " + msg + "\nSend Claude a screenshot of this window."); sys.exit(1)


def git(*a, check=True):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode: stop((r.stdout + r.stderr).strip()[-900:])
    return r.stdout.strip()


def digest(p): return hashlib.sha1(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def walk(top):
    for d, dirs, files in os.walk(top):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in files: yield Path(d) / f


def py(*a): return subprocess.run([sys.executable, *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


if not (ROOT / "engine").is_dir() or not (ROOT / "Start Studio.bat").exists(): stop("This is not the content engine folder (Start Studio.bat is missing).")
with socket.socket() as k:
    k.settimeout(1)
    if k.connect_ex(("127.0.0.1", 8765)) == 0: stop("The Studio is still open. Close its black window, then run this again.")
linked = (ROOT / ".git").exists()

print("1/5 Backing up your code and post records...")
bak = ROOT.parent / f"studio-backup-{STAMP}.zip"
with zipfile.ZipFile(bak, "w", zipfile.ZIP_DEFLATED) as z:
    for p in walk(ROOT):
        if p.suffix.lower() in SMALL and p.stat().st_size < 8_000_000: z.write(p, p.relative_to(ROOT))
print("    " + str(bak))
if linked:
    if (ROOT / ".git/rebase-merge").exists() or (ROOT / ".git/rebase-apply").exists(): git("rebase", "--quit")
    if not git("branch", "--show-current"): stop("Git is not on a branch.")
    git("branch", "-f", f"backup-{STAMP}")

print("2/5 Checking for changes of yours that this update doesn't know...")
unknown = []
for rel, known in INFO["known"].items():
    p = ROOT / rel
    if p.exists() and digest(p) not in known: unknown.append(rel)
if unknown: stop("These files have edits that Claude has not seen, so nothing was replaced:\n  " + "\n  ".join(unknown) + f"\nSend Claude this file too: {bak}")

print("3/5 Copying the new version and bringing back missing files...")
for p in NEW.rglob("*"):
    if p.is_file():
        q = ROOT / p.relative_to(NEW); q.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, q)
if linked:
    for c in INFO["restore_from"]:
        for rel in git("-c", "core.quotepath=off", "ls-tree", "-r", "--name-only", c, "--", *INFO["restore"], check=False).splitlines():
            if not (ROOT / rel).exists():
                data = subprocess.run(["git", "show", f"{c}:{rel}"], cwd=ROOT, capture_output=True)
                if data.returncode == 0:
                    (ROOT / rel).parent.mkdir(parents=True, exist_ok=True); (ROOT / rel).write_bytes(data.stdout); print("    back: " + rel)

print("4/5 Testing it...")
probe = ("-c", "import engine.pack, engine.results_pack, engine.style_refs, engine.gitsync, studio.server; print('OK')")
r = py(*probe)
if r.returncode:
    print("    Installing missing Python parts (this can take a few minutes)...")
    py("-m", "pip", "install", "-q", "-r", "requirements.txt"); r = py(*probe)
    if r.returncode: stop("The new version does not start:\n" + r.stderr[-900:])
r = py("-m", "engine", "scrub")
if r.returncode: stop(r.stderr[-900:])

if linked:
    print("5/5 Joining with GitHub...")
    git("rm", "-r", "-q", "--cached", "--ignore-unmatch", ".venv")
    git("add", "--", *INFO["commit"]); git("add", "-A", "--", "packages")
    git("commit", "-q", "-m", INFO["message"], check=False)
    r = py("-m", "engine", "sync", "--send")
    if not r.returncode:          # GitHub's copies can bring an old saved token back: clean once more and send
        py("-m", "engine", "scrub"); r = py("-m", "engine", "sync", "--send")
    if not r.returncode: print("    Sent to GitHub.")
    else: print("    " + (r.stdout + r.stderr).strip()[-900:].replace("\n", "\n    ") + "\n    The Studio is installed and works on this PC. Only sending to GitHub failed: send Claude a screenshot.")
else: r = None; print("5/5 This folder is not linked to GitHub, skipped.")

if not INFO.get("find_team_desk"): print("\nDONE. Open Start Studio.bat."); sys.exit(0)
print("6/6 Looking for the Team desk code...")
MARK = (b"odd-team", b"oddteam", b"odd_team"); CODE = {".py", ".js", ".html", ".yml", ".md", ".css", ".cjs"}
home = Path.home(); found = {}
def take(name, data):
    if any(m in data for m in MARK): found.setdefault(hashlib.sha1(data).hexdigest(), (name, data))
if (ROOT / "oddteam").is_dir():
    for p in walk(ROOT / "oddteam"):
        if p.suffix.lower() in CODE and p.stat().st_size < 2_000_000: d = p.read_bytes(); found[str(p)] = ("oddteam/" + p.relative_to(ROOT / "oddteam").as_posix(), d)
for app in ("Code", "Cursor", "Windsurf", "Antigravity"):
    h = Path(os.environ.get("APPDATA") or home) / app / "User" / "History"
    for p in h.rglob("*") if h.is_dir() else []:
        if p.is_file() and p.suffix in CODE and p.stat().st_size < 3_000_000:
            try: take(f"editor-history/{app}/{p.parent.name}/{p.name}", p.read_bytes())
            except OSError: pass
for zp in (home / "Downloads").glob("*.zip"):
    if zp.name.startswith(("studio-now", "team-desk", "studio-backup")): continue
    try:
        with zipfile.ZipFile(zp) as z:
            for i in z.infolist():
                if Path(i.filename).suffix in CODE and i.file_size < 3_000_000 and ".." not in i.filename: take(f"zips/{zp.stem}/{i.filename.lstrip('/')}", z.read(i))
    except Exception: pass
if found:
    out = home / "Downloads" / "team-desk.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in found.values(): z.writestr(n, d)
    print(f"    Found {len(found)} files. Send this to Claude: {out}")
else: print("    None found on this PC.")
print("\nDONE. Open Start Studio.bat: Content packs and Liked posts are in the menu.")
