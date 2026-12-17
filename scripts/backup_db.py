"""Back up celtics.db to a PRIVATE git repo (a separate one from the public project).

    one time:  create a private repo on GitHub (e.g. celtics-hub-backups) and clone it:
                 git clone https://github.com/YOUR_NAME/celtics-hub-backups.git ~/Desktop/celtics-hub-backups
    each time: python -m scripts.backup_db                       # uses ~/Desktop/celtics-hub-backups
               python -m scripts.backup_db --repo /path/to/clone --keep 14 --no-push

It takes a consistent snapshot with SQLite's own backup API (safe while the server is running, WAL included), compresses it to
celtics-YYYY-MM-DD.db.gz in the backup repo, keeps the newest --keep files (default 10, so the repo stays small), commits and pushes.
Restore:   gunzip -c celtics-2026-12-17.db.gz > celtics.db   (with the server stopped)
"""
import argparse, gzip, shutil, sqlite3, subprocess, sys, tempfile
from datetime import date
from pathlib import Path
from app.config import DB_PATH

def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="~/Desktop/celtics-hub-backups"); ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--db", default=str(DB_PATH)); ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args(argv)
    repo, src = Path(a.repo).expanduser(), Path(a.db).expanduser()
    if not src.is_file():
        print(f"cannot find the database at {src}"); return 1
    if not (repo / ".git").is_dir():
        print(f"{repo} is not a git clone. Create a private GitHub repo and run:\n  git clone https://github.com/YOUR_NAME/celtics-hub-backups.git {repo}"); return 1
    out = repo / f"celtics-{date.today().isoformat()}.db.gz"
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "snap.db"
        s, d = sqlite3.connect(f"file:{src}?mode=ro", uri=True), sqlite3.connect(snap)
        with d:
            s.backup(d)
        s.close(); d.close()
        ok = sqlite3.connect(snap).execute("PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            print(f"snapshot failed its integrity check: {ok}"); return 1
        with open(snap, "rb") as f_in, open(out, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", compresslevel=9, mtime=0) as f_out:
            shutil.copyfileobj(f_in, f_out)     # mtime=0: identical data gives an identical file
    mb = out.stat().st_size / 1e6
    print(f"snapshot saved: {out.name} ({mb:.1f} MB compressed)")
    if mb > 90:
        print("warning: GitHub rejects files over 100 MB; this database has outgrown a plain git backup"); return 1
    olds = sorted(repo.glob("celtics-*.db.gz"))
    for f in olds[:-a.keep] if a.keep > 0 else []:
        f.unlink(); print(f"removed old backup {f.name}")
    git(repo, "add", "-A")
    if not git(repo, "status", "--porcelain").stdout.strip():
        print("nothing changed since the last backup"); return 0
    c = git(repo, "commit", "-m", f"Backup {date.today().isoformat()}")
    if c.returncode:
        print(c.stderr or c.stdout); return 1
    if a.no_push:
        print("committed (not pushed)"); return 0
    p = git(repo, "push")
    if p.returncode:
        print("push failed:\n" + (p.stderr or p.stdout)); return 1
    print("pushed to GitHub")
    return 0

if __name__ == "__main__":
    sys.exit(main())
