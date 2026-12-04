#!/usr/bin/env python3
"""Library check. Run before every push of reading-data.
Fails (exit 1) if a record misses a required field, a slug/id is duplicated,
added_at/created_at don't parse, or tags/read_minutes are malformed.
summary length (<=280) is enforced only for records added on/after V2_START (G1 new items);
older over-long summaries are reported as warnings (B1 must not rewrite them).
Usage: check_library.py [path/to/library.json] [--meta path/to/bot/meta.json]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from domains import LEGACY, SWITCH_AT
from datetime import datetime

V2_START = "1970-01-01T00:00:00Z"  # summaries over 280 characters are errors for every record
REQ_STR = ["id", "slug", "title", "url", "created_at", "added_at", "source", "source_label", "source_type", "summary"]


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main(argv):
    path = next((a for a in argv if not a.startswith("--") and a.endswith(".json") and "meta" not in a), "library.json")
    meta = argv[argv.index("--meta") + 1] if "--meta" in argv else None
    L = json.load(open(path))
    errs, warns = [], []
    domains = set(json.load(open(meta)).get("domains", [])) if meta else None
    seen_slug, seen_id = set(), set()
    for i, r in enumerate(L):
        k = r.get("slug") or f"#{i}"
        for f in REQ_STR:
            if not isinstance(r.get(f), str) or not r[f].strip():
                errs.append(f"{k}: missing {f}")
        if not isinstance(r.get("title_is_generated"), bool): errs.append(f"{k}: title_is_generated not bool")
        if not isinstance(r.get("words"), int): errs.append(f"{k}: words not int")
        if not isinstance(r.get("read_minutes"), int) or r["read_minutes"] < 1: errs.append(f"{k}: read_minutes < 1")
        if not isinstance(r.get("lede"), str): errs.append(f"{k}: missing lede")
        elif not r["lede"].strip(): warns.append(f"{k}: empty lede")
        t = r.get("tags")
        if not isinstance(t, list) or not 1 <= len(t) <= 3 or not all(isinstance(x, str) and x for x in t):
            errs.append(f"{k}: tags must be 1-3 strings")
        elif domains is not None and t[0] not in domains:
            try: after = iso(r.get("added_at") or "") >= iso(SWITCH_AT)
            except Exception: after = False
            if t[0] in LEGACY and not after: warns.append(f"{k}: legacy first tag {t[0]!r} (maps to {LEGACY[t[0]]!r})")
            else: errs.append(f"{k}: first tag {t[0]!r} not in bot/meta.json domains")
        for f in ("added_at", "created_at"):
            try: iso(r.get(f) or "")
            except Exception: errs.append(f"{k}: {f} doesn't parse: {r.get(f)!r}")
        if r.get("slug") in seen_slug: errs.append(f"{k}: duplicate slug")
        if r.get("id") in seen_id: errs.append(f"{k}: duplicate id")
        seen_slug.add(r.get("slug")); seen_id.add(r.get("id"))
        if isinstance(r.get("summary"), str) and len(r["summary"]) > 280:
            try: new = iso(r["added_at"]) >= iso(V2_START)
            except Exception: new = False
            (errs if new else warns).append(f"{k}: summary {len(r['summary'])} chars > 280")
    print(f"check_library: {len(L)} records, {len(errs)} errors, {len(warns)} warnings")
    for e in errs[:50]: print("  ERROR", e)
    if warns: print(f"  warnings: {len(warns)} (first 5)"); [print("  warn", w) for w in warns[:5]]
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
