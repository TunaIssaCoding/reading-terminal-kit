#!/usr/bin/env python3
"""Daily routine entry point. Order: intake (X bookmarks, ad hoc essays) -> note summaries -> transcription -> publish.

  maintenance.py init                 create the workshop folders and an empty library.json (run once)
  maintenance.py status [<day>]       bookmark watermark, paid to-dos, slug files waiting for <day>
  maintenance.py publish <day>        one commit with every slug file for <day>; advances the bookmark watermark
The agent steps are in README.md, "Daily routine".
"""
import json, subprocess, sys
from datetime import date
from common import HERE, LIB, REPO, ensure_workshop, load_state, save_state


def slug_files(day):
    c = [LIB / "staging" / f"daily-{day}-slugs.txt", LIB / "staging" / f"{day}-slugs.txt"]
    return [p for p in c if p.exists() and p.read_text().strip()]


def init(day=None):
    ensure_workshop()
    if not (REPO / ".git").exists():
        sys.exit(f"Clone your private reading-data repository to {REPO} first (config \"data_repo\").")
    print("workshop ready:", LIB)


def status(day):
    st = load_state()
    print("bookmarks_watermark:", st.get("bookmarks_watermark"))
    for tf in sorted((LIB / "staging").glob("*-paid-todo.json")):
        q = json.load(open(tf)); print(f"{tf.name}: {len(q)} waiting for signed-in capture", [x["title"][:50] for x in q])
    print("slug files for", day, [p.name for p in slug_files(day)])


def publish(day):
    fs = slug_files(day)
    if not fs: print("nothing to publish for", day)
    else:
        parts = [f"{len(p.read_text().split())} {'X bookmarks' if p.name.startswith('daily-') else 'other'}" for p in fs]
        r = subprocess.run([sys.executable, str(HERE / "sync_repo.py"), *[str(p) for p in fs], "-m", f"Daily intake {day}: " + ", ".join(parts)])
        if r.returncode: sys.exit(r.returncode)
    p1 = LIB / "raw" / f"bookmarks-{day}.p1.json"
    if p1.exists():
        d = json.load(open(p1))
        if d.get("data"):
            st = load_state(); st["bookmarks_watermark"] = d["data"][0]["id"]; save_state(st)
            print("watermark ->", st["bookmarks_watermark"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    day = sys.argv[2] if len(sys.argv) > 2 else date.today().isoformat()
    {"init": init, "status": status, "publish": publish}[cmd](day)
