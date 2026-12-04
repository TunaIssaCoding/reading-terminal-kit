#!/usr/bin/env python3
"""Publish library records to your private reading-data repository (wraps publish.py).

  sync_repo.py <slugfile|slug,...> [<slugfile> ...] [--update] -m "commit message"
  sync_repo.py --all-changed -m "..."     (every local record that differs from the repo copy)

For each slug: copies pdf/<slug>.pdf -> assets/pdf/ (when there is one), images/* -> assets/images/, writes articles/<slug>.md from
body_markdown, appends (or with --update replaces) the record in library.json without body_markdown and with
assets/ paths, updates search-index.json and bot/meta.json updated_at. Never touches user/.
Then publish.py: check_library.py, git pull --rebase, commit, push (retries; never force-push).
If GitHub times out, just rerun the same command: it is idempotent.
"""
import json, shutil, subprocess, sys
from pathlib import Path
from common import CFG, LIB, REPO, HERE, now_iso, search_text


def repo_record(r):
    o = {k: v for k, v in r.items() if k != "body_markdown"}
    if r.get("pdf_path"):
        o["pdf_path"] = "assets/" + r["pdf_path"] if not r["pdf_path"].startswith("assets/") else r["pdf_path"]
    o["images"] = [p if p.startswith("assets/") else "assets/" + p for p in r.get("images", [])]
    return o


def main(argv):
    msg = argv[argv.index("-m") + 1]
    update = "--update" in argv
    args = [a for i, a in enumerate(argv) if not a.startswith("--") and a != "-m" and argv[i - 1] != "-m"]
    subprocess.run(["git", "-C", str(REPO), "pull", "-q", "--rebase", "--autostash", "origin", CFG["branch"]], check=True)
    local = {r["slug"]: r for r in json.load(open(LIB / "library.json"))}
    repo = json.load(open(REPO / "library.json")); idx = {r["slug"]: i for i, r in enumerate(repo)}
    if "--all-changed" in argv:
        slugs = [s for s, r in local.items() if s not in idx or repo[idx[s]] != repo_record(r)]
        update = True
    else:
        slugs = []
        for a in args:
            # A slug file (absolute, relative to here, or relative to the workshop), or comma-separated slugs.
            f = next((p for p in (Path(a), LIB / a) if p.is_file()), None)
            src = f.read_text().split() if f else a.split(",")
            slugs += [s for s in src if s]
        unknown = [s for s in slugs if s not in local]
        if unknown: sys.exit(f"not in the workshop library.json: {', '.join(unknown)}")
    paths = set()
    si = json.load(open(REPO / "search-index.json"))
    for s in dict.fromkeys(slugs):
        r = local[s]
        if s in idx and not update:
            print("skip (exists; use --update):", s); continue
        if r.get("pdf_path"):
            (REPO / "assets" / "pdf").mkdir(parents=True, exist_ok=True)
            shutil.copy2(LIB / r["pdf_path"], REPO / "assets" / "pdf" / f"{s}.pdf"); paths.add(f"assets/pdf/{s}.pdf")
        for im in r.get("images", []):
            dst = REPO / "assets" / im.removeprefix("assets/")
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(LIB / im.removeprefix("assets/"), dst)
            paths.add("assets/" + im.removeprefix("assets/"))
        (REPO / "articles" / f"{s}.md").write_text(r["body_markdown"]); paths.add(f"articles/{s}.md")
        rr = repo_record(r)
        if s in idx: repo[idx[s]] = rr
        else: idx[s] = len(repo); repo.append(rr)
        si[s] = search_text(r["body_markdown"])
        print("sync", s)
    if not paths:
        print("nothing to sync"); return
    with open(REPO / "library.json", "w") as f:
        json.dump(repo, f, ensure_ascii=False, indent=2); f.write("\n")
    with open(REPO / "search-index.json", "w") as f:
        json.dump(si, f, ensure_ascii=False)
    meta = json.load(open(REPO / "bot" / "meta.json")); meta["updated_at"] = now_iso()
    with open(REPO / "bot" / "meta.json", "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2); f.write("\n")
    paths |= {"library.json", "search-index.json", "bot/meta.json"}
    r = subprocess.run([sys.executable, str(HERE / "publish.py"), "-m", msg, *sorted(paths)])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main(sys.argv[1:])
