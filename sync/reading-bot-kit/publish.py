#!/usr/bin/env python3
"""Minimal reading-data publisher.
Rules: work in your clone (config "data_repo"); git pull --rebase before and after; never force-push;
never stage anything under user/ (that is the app's data); runs check_library.py before pushing.
Usage: publish.py -m "message" path [path ...]   (paths relative to the repo root)
"""
import subprocess, sys, time
from pathlib import Path
from config import CFG
REPO = CFG["data_repo"]
BRANCH = CFG["branch"]
CHECK = str(Path(__file__).resolve().parent / "check_library.py")


def git(*a, check=True):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, check=check)


def main(argv):
    msg = argv[argv.index("-m") + 1]
    paths = [p for i, p in enumerate(argv) if p != "-m" and (i == 0 or argv[i - 1] != "-m")]
    if not paths or any(p.strip("./").startswith("user") for p in paths):
        sys.exit("refusing: no paths, or a path under user/")
    if subprocess.run([sys.executable, CHECK, f"{REPO}/library.json", "--meta", f"{REPO}/bot/meta.json"]).returncode:
        sys.exit("check_library failed; not publishing")
    git("pull", "--rebase", "--autostash", "origin", BRANCH)
    git("add", "--", *paths)
    staged = git("diff", "--cached", "--name-only").stdout.split()
    if any(s.startswith("user/") for s in staged):
        git("reset", "-q"); sys.exit("refusing: user/ staged")
    if not staged:
        print("nothing to commit"); return
    git("commit", "-q", "-m", msg)
    for attempt in range(4):
        r = git("push", "origin", f"HEAD:{BRANCH}", check=False)
        if r.returncode == 0:
            git("pull", "--rebase", "origin", BRANCH)
            print("published", git("rev-parse", "--short", "HEAD").stdout.strip(), "files:", len(staged)); return
        print("push rejected/failed, attempt", attempt + 1, r.stderr.strip().splitlines()[-1:] if r.stderr else "")
        time.sleep(5 * (attempt + 1))
        git("pull", "--rebase", "origin", BRANCH)
    sys.exit("push failed after retries; commit is local only")


if __name__ == "__main__":
    main(sys.argv[1:])
