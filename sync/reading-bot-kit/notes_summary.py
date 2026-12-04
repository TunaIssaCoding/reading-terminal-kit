#!/usr/bin/env python3
"""Notes on your owner's notes, plus suggested connections -> bot/summaries/<slug>.md
(the app shows it in a box at the end of the article).

  notes_summary.py todo     pull reading-data; for each annotated article whose notes changed since its summary,
                            write staging/summaries/<slug>.todo.json: title, library summary, the notes and
                            highlights, and a shortlist of up to 30 related articles. At most 20 per run,
                            newest notes first. Prints the slugs.
  (agent)                   for each todo, write staging/summaries/<slug>.out.json:
                            {"about": "2-4 sentences on what the notes argue or ask",
                             "about_by": "<model or bot that wrote it>",
                             "connections": [{"slug": "<from the shortlist>", "why": "one line"}],
                             "connections_by": "<model or bot that picked them>"}
  notes_summary.py write    check every .out.json, write bot/summaries/<slug>.md and publish one commit.

Only reads user/; never writes it.
"""
import json, re, subprocess, sys
from common import CFG, HERE, LIB, REPO, now_iso

TODO_DIR = LIB / "staging" / "summaries"
MAX_PER_RUN = 20
SHORTLIST = 30


def substantial(notes):
    gone = notes.get("deleted_highlights") or {}
    noted = [h for h in notes.get("highlights", [])
             if not h.get("deleted") and not gone.get(h.get("id")) and str(h.get("note", "")).strip()]
    return bool(noted) or len(str(notes.get("long_notes", "")).strip()) >= 200


def summarised_at(slug):
    f = REPO / "bot" / "summaries" / f"{slug}.md"
    if not f.exists():
        return ""
    m = re.search(r"^notes_updated_at:\s*(\S+)", f.read_text(), re.M)
    return m.group(1).strip("\"'") if m else ""


def todo():
    subprocess.run(["git", "-C", str(REPO), "pull", "-q", "--rebase", "--autostash", "origin", CFG["branch"]], check=True)
    lib = json.load(open(REPO / "library.json"))
    by_slug = {r["slug"]: r for r in lib}
    state_file = REPO / "user" / "state.json"
    state = json.load(open(state_file)) if state_file.exists() else {}
    notes_dir = REPO / "user" / "notes"
    picks = []
    for f in sorted(notes_dir.glob("*.json")) if notes_dir.exists() else []:
        slug, notes = f.stem, json.load(open(f))
        if slug not in by_slug or not substantial(notes):
            continue
        changed = notes.get("updated_at") or ""
        if changed and changed <= summarised_at(slug):
            continue
        picks.append((changed, slug, notes))
    picks.sort(reverse=True)
    TODO_DIR.mkdir(parents=True, exist_ok=True)
    for changed, slug, notes in picks[:MAX_PER_RUN]:
        rec = by_slug[slug]
        tags = set(rec.get("tags", []))

        def score(r):
            st = state.get(str(r["id"]), {})
            return 2 * len(tags & set(r.get("tags", []))) + bool(st.get("starred")) + (st.get("progress") == "finished")

        related = sorted((r for r in lib if r["slug"] != slug), key=score, reverse=True)
        shortlist = [{"slug": r["slug"], "title": r["title"], "tags": r.get("tags", []), "summary": r.get("summary", "")}
                     for r in related[:SHORTLIST] if score(r) > 0]
        gone = notes.get("deleted_highlights") or {}
        item = {"slug": slug, "title": rec["title"], "summary": rec.get("summary", ""), "notes_updated_at": changed,
                "long_notes": notes.get("long_notes", ""),
                "highlights": [{"quote": h.get("quote", ""), "note": h.get("note", "")} for h in notes.get("highlights", [])
                               if not h.get("deleted") and not gone.get(h.get("id"))],
                "shortlist": shortlist}
        json.dump(item, open(TODO_DIR / f"{slug}.todo.json", "w"), indent=1, ensure_ascii=False)
        print(slug)
    if not picks:
        print("no notes need a summary")


def problems(out, shortlist):
    errs = []
    about = str(out.get("about", "")).strip()
    if not about:
        errs.append("about is empty")
    if len(about) > 900:
        errs.append("about is over 900 characters")
    if about.lower().startswith(("this article", "the article", "this essay")):
        errs.append("about should discuss the notes, not summarise the article")
    links = out.get("connections") or []
    if len(links) > 3:
        errs.append("more than 3 connections")
    allowed = {c["slug"] for c in shortlist}
    for c in links:
        if c.get("slug") not in allowed:
            errs.append(f"connection {c.get('slug')!r} is not on the shortlist")
        if not str(c.get("why", "")).strip():
            errs.append(f"connection {c.get('slug')!r} has no why")
    return errs


def write():
    paths = []
    for todo_file in sorted(TODO_DIR.glob("*.todo.json")):
        slug = todo_file.name[:-len(".todo.json")]
        out_file = TODO_DIR / f"{slug}.out.json"
        if not out_file.exists():
            print("waiting for", out_file.name)
            continue
        item, out = json.load(open(todo_file)), json.load(open(out_file))
        errs = problems(out, item["shortlist"])
        if errs:
            print(slug, "NOT written:", "; ".join(errs))
            continue
        titles = {c["slug"]: c["title"] for c in item["shortlist"]}
        lines = ["---", f"generated_at: {now_iso()}", f"notes_updated_at: {item['notes_updated_at']}",
                 f"summary_by: {out.get('about_by') or 'Reading bot'}",
                 f"connections_by: {out.get('connections_by') or 'Reading bot'}", "---",
                 "## About your notes", str(out["about"]).strip(), ""]
        if out.get("connections"):
            lines.append("## Connections")
            for c in out["connections"]:
                title = titles[c["slug"]].replace("|", "/").replace("]", ")")
                lines.append(f"- [[{c['slug']}|{title}]]: {str(c['why']).strip()}")
        (REPO / "bot" / "summaries").mkdir(parents=True, exist_ok=True)
        (REPO / "bot" / "summaries" / f"{slug}.md").write_text("\n".join(lines).rstrip() + "\n")
        paths.append(f"bot/summaries/{slug}.md")
        todo_file.unlink()
        out_file.unlink()
        print("wrote", slug)
    if paths:
        r = subprocess.run([sys.executable, str(HERE / "publish.py"), "-m", f"Note summaries: {len(paths)}", *paths])
        sys.exit(r.returncode)


if __name__ == "__main__":
    {"todo": todo, "write": write}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
