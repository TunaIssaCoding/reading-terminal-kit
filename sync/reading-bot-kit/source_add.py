#!/usr/bin/env python3
"""Merge staged followed-source posts (from a poller you write) or one ad hoc essay into library.json.
Every record goes through common.make_record -> v2_fields.apply_v2.

  source_add.py staged <staging/poll/<date>.json> <staging/poll/<date>.meta.json>
  source_add.py essay <raw/essays/<name>.md> <staging/shared/<name>-meta.json>
     meta: {"id","url","title","author","handle","source","created_at","tags","summary", optional "starred","publication"}
Writes staging/<name>-slugs.txt; publish it with sync_repo.py, or name the essay file <day>.md so that
maintenance.py publish <day> picks it up with the day's intake.
"""
import json, sys
from pathlib import Path
from common import LIB, PAID_PUBLICATIONS, add_records, make_record, next_order, render, unique_slug, word_count, LibraryLock


def build(e, m, lib):
    title = e.get("title") or m.get("title")
    slug = unique_slug(title, lib)
    rec_in = {"id": e["id"], "slug": slug, "title": title, "title_is_generated": not e.get("title"),
              "author": e["author"], "handle": e.get("handle", ""), "url": e["url"], "created_at": e["created_at"],
              "bookmarked_order": next_order(lib), "source_type": "essay", "source": e["source"],
              "publication": e.get("publication") or PAID_PUBLICATIONS.get(e["source"]), "words": word_count(e["body"]),
              "tags": m["tags"], "summary": m["summary"], "link_url": e.get("link_url"),
              "full_text_from": e.get("full_text_from")}
    imgs = [Path(p) for p in e.get("images", [])]
    cover = Path(e["cover"]) if e.get("cover") else None
    r = render(rec_in, e["body"], cover=cover)
    assert r["ok"] and r["coverage"] >= 0.9, (e["id"], r)
    rec_in["body_markdown"] = e["body"]
    return make_record(rec_in, lib, r, ([cover] if cover else []) + imgs)


def staged(path, metaf):
    items = json.load(open(path)); meta = json.load(open(metaf))
    lib = json.load(open(LIB / "library.json")); have = {r["id"] for r in lib}
    recs = []
    for e in items:
        if e["id"] in have or e["id"] not in meta: continue
        rec = build(e, meta[e["id"]], lib + recs); recs.append(rec); print("staged", rec["slug"])
    slugs = add_records(recs)
    out = LIB / "staging" / (Path(path).stem + "-slugs.txt"); out.write_text("\n".join(slugs) + ("\n" if slugs else ""))
    print(f"added {len(slugs)} -> {out}")


def essay(mdpath, metaf):
    m = json.load(open(metaf)); body = open(mdpath).read()
    lib = json.load(open(LIB / "library.json"))
    if any(r["id"] == m["id"] or r["url"].rstrip("/") == m["url"].rstrip("/") for r in lib): sys.exit("already in library")
    e = {**m, "body": body}
    rec = build(e, m, lib)
    if m.get("starred"): rec["starred"] = True
    slugs = add_records([rec])
    out = LIB / "staging" / (Path(mdpath).stem + "-slugs.txt"); out.write_text("\n".join(slugs) + "\n")
    print("added", slugs, "->", out)


if __name__ == "__main__":
    {"staged": staged, "essay": essay}[sys.argv[1]](sys.argv[2], sys.argv[3])
