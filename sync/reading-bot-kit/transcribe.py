#!/usr/bin/env python3
"""Turn images that are just writing (a screenshot of paragraphs, a post, a document page, a list) into article
text, so it can be read, highlighted and searched.

  transcribe.py todo [--limit 100]   list images of up to <limit> articles not checked yet
                                     -> staging/transcribe/todo.json
  (agent)                            look at each image with a vision model and write staging/transcribe/results.json:
      {"images": {"<image from todo>": {"text_only": true, "transcript": "...", "by": "<model or bot>"}
                                       or {"failed": true}},
       "articles": {"<slug>": {"summary": "...", "tags": ["...", "..."]}}}   <- optional rewrites for changed articles
  transcribe.py apply                insert the transcripts, update the records, record progress,
                                     write staging/transcribe-<day>-slugs.txt
  then publish:  sync_repo.py staging/transcribe-<day>-slugs.txt --update -m "Transcribe text images"

Rules: word for word, keeping paragraphs, headings and lists; no summarising and no "The image shows".
Skip charts, diagrams, infographics, photos, memes and anything where the picture matters more than the words,
and images with fewer than 15 words. Never change the article's existing text: highlights are anchored to it.
Each image is checked once; staging/transcribe/progress.json remembers it as transcribed, skipped or failed.
"""
import json, math, sys
from datetime import date
from pathlib import Path
from common import LIB, LibraryLock, word_count
from domains import normalize_tags
from v2_fields import make_lede

DIR = LIB / "staging" / "transcribe"
PROGRESS = DIR / "progress.json"


def load(path, default):
    return json.load(open(path)) if path.exists() else default


def repo_path(image):
    return image if image.startswith("assets/") else "assets/" + image


def todo(limit=100):
    done = load(PROGRESS, {})
    items, articles = [], 0
    for r in json.load(open(LIB / "library.json")):
        images = r.get("images") or []
        waiting = [(i, im) for i, im in enumerate(images, 1) if repo_path(im) not in done]
        if not waiting:
            continue
        if articles >= limit:
            break
        articles += 1
        for i, im in waiting:
            items.append({"slug": r["slug"], "image": repo_path(im), "file": str(LIB / im.removeprefix("assets/")),
                          "index": i, "total": len(images),
                          "in_body": f"assets/images/{Path(im).name}" in (r.get("body_markdown") or "")})
    DIR.mkdir(parents=True, exist_ok=True)
    json.dump(items, open(DIR / "todo.json", "w"), indent=1)
    print(f"{len(items)} images in {articles} articles -> {DIR / 'todo.json'}")


def apply():
    results = load(DIR / "results.json", None)
    if not results:
        sys.exit(f"write {DIR / 'results.json'} first")
    done, items = load(PROGRESS, {}), load(DIR / "todo.json", [])
    by_slug = {}
    for t in items:
        by_slug.setdefault(t["slug"], []).append(t)
    changed = []
    lock = LibraryLock()
    lib = lock.__enter__()
    try:
        records = {r["slug"]: r for r in lib}
        for slug, images in by_slug.items():
            r = records.get(slug)
            if not r:
                continue
            body, added, who = r.get("body_markdown") or "", [], set()
            for t in images:
                out = results.get("images", {}).get(t["image"])
                if out is None:
                    continue  # not looked at yet; stays in the next todo
                if out.get("failed"):
                    done[t["image"]] = "failed"
                    continue
                text = str(out.get("transcript", "")).strip()
                if not out.get("text_only") or word_count(text) < 15:
                    done[t["image"]] = "skipped"
                    continue
                by = out.get("by") or "Reading bot"
                block = f"\n\n---\n\n*Text from image {t['index']} of {t['total']}, transcribed by {by}:*\n\n{text}\n"
                at = body.find(f"assets/images/{Path(t['image']).name}")
                if at != -1:
                    end = body.find("\n", at)
                    end = len(body) if end == -1 else end
                    body = body[:end] + block + body[end:]
                else:
                    body = body.rstrip() + block
                added.append(t["image"])
                who.add(by)
                done[t["image"]] = "transcribed"
            if not added:
                continue
            r["body_markdown"] = body
            r["words"] = word_count(body)
            r["read_minutes"] = max(1, math.ceil(r["words"] / 230))
            r["lede"] = make_lede(body, r.get("title", "")) or r.get("lede", "")
            r["transcribed_images"] = sorted(set(r.get("transcribed_images", [])) | set(added))
            r["transcribed_by"] = ", ".join(sorted(who))
            rewrite = (results.get("articles") or {}).get(slug) or {}
            if rewrite.get("summary"):
                if len(rewrite["summary"]) > 280:
                    sys.exit(f"{slug}: summary over 280 characters")
                r["summary"] = rewrite["summary"]
            if rewrite.get("tags"):
                r["tags"] = normalize_tags(rewrite["tags"])
            changed.append(slug)
        lock.save()
    finally:
        lock.__exit__()
    json.dump(done, open(PROGRESS, "w"), indent=1)
    day = date.today().isoformat()
    slugs = LIB / "staging" / f"transcribe-{day}-slugs.txt"
    slugs.write_text("".join(f"{s}\n" for s in changed))
    (DIR / "results.json").rename(DIR / f"results-{day}.json")
    print(f"{len(changed)} articles changed -> {slugs}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "todo":
        todo(int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 100)
    elif cmd == "apply":
        apply()
    else:
        print(__doc__)
