#!/usr/bin/env python3
"""Daily X-bookmark intake, step 2: merge the Reading bot's metadata into the draft, render PDFs and add the
records to library.json (v2 fields via common.make_record -> v2_fields.apply_v2). Keeps existing records untouched.

  daily_add.py <day>     reads staging/daily/<day>.draft.json + <day>.meta.json
                          writes raw/daily/<day>.json, html/, pdf/, library.json, staging/daily-<day>-slugs.txt
"""
import json, sys
from pathlib import Path
from common import LIB, REPO, add_records, make_record, render, unique_slug, word_count
from domains import normalize_tags


def domains():
    return json.load(open(REPO / "bot" / "meta.json")).get("domains", [])


def validate_meta(eid, m, doms):
    errs = []
    if not (1 <= len(m.get("tags", [])) <= 3): errs.append("1-3 tags")
    elif doms and m["tags"][0] not in doms: errs.append(f"tag1 {m['tags'][0]!r} not a domain")
    s = m.get("summary", "")
    if not s.strip() or len(s) > 280: errs.append(f"summary length {len(s)}")
    if s.lower().startswith(("this article", "this post", "this essay")): errs.append("summary opener")
    if errs: raise SystemExit(f"{eid}: " + "; ".join(errs))


def main(day):
    draft = json.load(open(LIB / "staging" / "daily" / f"{day}.draft.json"))
    meta = json.load(open(LIB / "staging" / "daily" / f"{day}.meta.json"))
    doms = domains(); lib = json.load(open(LIB / "library.json")); have = {r["id"] for r in lib}
    recs, final = [], []
    for e in draft:
        if e["id"] in have: continue
        m = meta[e["id"]]; m["tags"] = normalize_tags(m.get("tags", [])); validate_meta(e["id"], m, doms)
        if m.get("title"):
            e["title"] = m["title"]; e["title_is_generated"] = m.get("title_is_generated", e["title"] is None or e["title_is_generated"])
            if e.get("source_type") in ("substack", "x_article") and "title_is_generated" not in m: e["title_is_generated"] = False
        if not e.get("title"): raise SystemExit(f"{e['id']}: needs a title")
        e["tags"], e["summary"] = m["tags"], m["summary"]
        slug = unique_slug(e["title"], lib + [{"slug": r["slug"]} for r in recs])
        words = word_count(e["body"])
        rec_in = {"id": e["id"], "slug": slug, "title": e["title"], "title_is_generated": bool(e["title_is_generated"]),
                  "author": e["author"], "handle": ("@" + e["handle"]) if e["handle"] and e["source_type"] != "substack" else e.get("handle", ""),
                  "url": e["url"], "created_at": e["created_at"].replace(".000Z", "Z") if e["source_type"] != "substack" else e["created_at"],
                  "bookmarked_order": int(e["order"]), "source_type": e["source_type"], "source": "x-bookmarks",
                  "words": words, "tags": e["tags"], "summary": e["summary"], "link_url": e.get("link_url"),
                  "publication": e.get("publication"), "via_tweet": e.get("via_tweet")}
        imgs = [Path(p) for p in e["images"]]
        body = e["body"]
        if e["source_type"] == "substack":
            r = render(rec_in, body)
        elif e["source_type"] == "x_article" and imgs:
            r = render(rec_in, body, cover=imgs[0], extra_images=imgs[1:])
        else:
            r = render(rec_in, body, extra_images=imgs)
        if not r["ok"] or r["coverage"] < 0.9:
            raise SystemExit(f"{e['id']}: PDF render failed or low coverage {r}")
        rec_in["body_markdown"] = body
        rec = make_record(rec_in, lib, r, imgs)
        recs.append(rec); final.append(e)
        print(rec["bookmarked_order"], rec["slug"], rec["source_type"], words, r)
    json.dump(final, open(LIB / "raw" / "daily" / f"{day}.json", "w"), indent=1, ensure_ascii=False, default=str)
    slugs = add_records(recs)
    (LIB / "staging" / f"daily-{day}-slugs.txt").write_text("\n".join(slugs) + ("\n" if slugs else ""))
    print(f"added {len(slugs)} records; slugs in staging/daily-{day}-slugs.txt")


if __name__ == "__main__":
    main(sys.argv[1])
