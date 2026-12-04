#!/usr/bin/env python3
"""Daily X-bookmark intake, step 1: turn raw bookmark pages + refs into a draft (generalised from the
per-day staging/daily/build_<day>.py scripts of 18-20 Nov). See poll_bookmarks.md for the agent steps.

  build_daily.py watermark <bookmarks-page.json>   -> "more" | "stop"
  build_daily.py refs-ids <day>                    -> ids for get_posts_by_ids (new bookmarks + their refs)
  build_daily.py draft <day>                       -> staging/daily/<day>.draft.json, <day>.meta-todo.json
Substack links: free posts become full-post items (substack_replace); paywalled ones are skipped, or queued
in staging/<source>-paid-todo.json when you pay for that publication (config "paid_hosts").
"""
import glob, html, json, re, sys
from common import LIB, dl_image, load_state, save_state, word_count, next_order
import substack_replace as SR

SKIP_HOSTS_LINK_ONLY = set()  # non-Substack paywalls are not detected automatically


def pages(day):
    fs = sorted(glob.glob(str(LIB / "raw" / f"bookmarks-{day}*.json")))
    return [json.load(open(f)) for f in fs]


def lib_ids():
    return {r["id"] for r in json.load(open(LIB / "library.json"))}


def new_bookmarks(day):
    st = load_state(); known = lib_ids() | set(st.get("skipped_bookmarks", {}))
    out = []
    for d in pages(day):
        for t in d.get("data", []):
            if t["id"] == st.get("bookmarks_watermark"): return out
            if t["id"] not in known and t["id"] not in {x["id"] for x in out}: out.append(t)
    return out


def cmd_watermark(path):
    d = json.load(open(path)); st = load_state(); known = lib_ids() | set(st.get("skipped_bookmarks", {}))
    ids = [t["id"] for t in d.get("data", [])]
    stop = st.get("bookmarks_watermark") in ids or (ids and all(i in known for i in ids[-10:])) or not d.get("meta", {}).get("next_token")
    print("stop" if stop else "more")


def cmd_refs_ids(day):
    ids = []
    for t in new_bookmarks(day):
        ids.append(t["id"]); ids += [r["id"] for r in t.get("referenced_posts", [])]
    print(",".join(dict.fromkeys(ids)))


def cmd_draft(day):
    ps = pages(day); new = new_bookmarks(day)
    rf_path = LIB / "raw" / f"refs-{day}.json"
    rf = json.load(open(rf_path)) if rf_path.exists() else {"data": [], "includes": {}}
    U, M, P = {}, {}, {}
    for src in ps + [rf]:
        inc = src.get("includes", {})
        for u in inc.get("users", []): U.setdefault(u["id"], u)
        for m in inc.get("media", []): M.setdefault(m["media_key"], m)
    full = lambda p: html.unescape((p.get("note_post") or {}).get("text") or p.get("text", ""))
    for src in ps + [rf]:
        for p in src.get("includes", {}).get("posts", []) + src.get("data", []):
            q = P.get(p["id"])
            if not q: P[p["id"]] = dict(p)
            else:
                merged = {**q, **p} if len(full(p)) >= len(full(q)) else {**p, **q}
                for k in ("attachments", "article", "entities", "author_id", "note_post"):
                    if k in q and k not in merged: merged[k] = q[k]
                    if k in p and k not in merged: merged[k] = p[k]
                P[p["id"]] = merged

    def strip_tco(t, p):
        for u in p.get("entities", {}).get("urls", []):
            if re.search(r"/(photo|video)/\d+$", u["expanded_url"]) or "i/article" in u["expanded_url"] or re.search(r"twitter\.com/\w+/status/|x\.com/\w+/status/", u["expanded_url"]):
                t = t.replace(u["url"], "")
            else:
                t = t.replace(u["url"], u["expanded_url"])
        t = re.sub(r"https://t\.co/\w+", "", t)
        return re.sub(r"[ \t]+\n", "\n", t).strip()
    paras = lambda t: re.sub(r"\n[ \t]+\n", "\n\n", t.replace("\r\n", "\n").strip())
    article_md = lambda t: "\n\n".join(l.strip() for l in t.replace("\r\n", "\n").split("\n") if l.strip())
    media = lambda p: [(M[k].get("url") or M[k].get("preview_image_url")) for k in p.get("attachments", {}).get("media_keys", []) if k in M and (M[k].get("url") or M[k].get("preview_image_url"))]
    vids = lambda p: [k for k in p.get("attachments", {}).get("media_keys", []) if M.get(k, {}).get("type") in ("video", "animated_gif")]
    ext_links = lambda p: [u for u in p.get("entities", {}).get("urls", []) if not re.search(r"(x|twitter)\.com", u["expanded_url"])]

    st = load_state(); skipped = st.setdefault("skipped_bookmarks", {})
    lib = json.load(open(LIB / "library.json")); base_order = next_order(lib, followed=False)
    out = []; n = 0
    for t0 in reversed(new):  # oldest first so newer bookmarks get more negative orders, as before
        t = P.get(t0["id"], t0)
        a = U.get(t.get("author_id"), {"name": "", "username": ""})
        turl = t.get("url") or f"https://x.com/{a['username']}/status/{t['id']}"
        # Substack link -> full post, or paywall skip/queue
        sub_links = [u["expanded_url"] for u in ext_links(t) if "/p/" in u["expanded_url"]]
        swapped = None
        for su in sub_links:
            status, post, body, imgs = SR.substack_entry(su)
            if status == "not-substack": continue
            if status == "paid":
                src = SR.paid_source_for(su)
                if src:
                    SR.queue_paid(src, {"title": post["title"], "url": post.get("canonical_url") or su, "date": post.get("post_date"),
                                        "slug": post.get("slug"), "audience": post.get("audience"), "via_tweet": turl})
                    skipped[t["id"]] = f"links paid {src} post; queued for signed-in capture"
                else:
                    skipped[t["id"]] = f"links paywalled post {su}; not a paid subscription"
                swapped = "skip"; break
            byl = (post.get("publishedBylines") or [{}])[0].get("name") or a["name"]
            pub = SR.publication_name(post) or (post.get("canonical_url") or su).split("//")[1].split(".")[0]
            n += 1
            swapped = {"id": t["id"], "order": base_order - n + 1, "author": f"{byl} ({pub})", "handle": "",
                       "url": post.get("canonical_url") or su, "created_at": post["post_date"], "source_type": "substack",
                       "body": body, "link_url": post.get("canonical_url") or su, "images": [str(p) for p in imgs],
                       "title": post["title"], "title_is_generated": False, "publication": pub, "via_tweet": turl,
                       "tags": [], "summary": ""}
            break
        if swapped == "skip": continue
        if swapped: out.append(swapped); continue
        imgs = []; st_type = "tweet"; parts = []
        if t.get("article"):
            st_type = "x_article"; ar = t["article"]
            body = article_md(ar.get("plain_text", ""))
            cm = ar.get("cover_media")
            if cm and cm in M: imgs.append(M[cm].get("url") or M[cm].get("preview_image_url"))
            for k in ar.get("media_entities", []) or []:
                if k in M: imgs.append(M[k].get("url") or M[k].get("preview_image_url"))
            intro = strip_tco(full(t), t)
            if intro: body = f'*Shared with the note: "{intro}"*\n\n' + body
            title = (ar.get("title") or "").strip() or None
        else:
            parts.append(paras(strip_tco(full(t), t))); imgs += media(t)
            if vids(t): parts.append("*This post includes a video; watch it on X: " + turl + "*")
            links = [u["expanded_url"] for u in ext_links(t)]
            for r in t.get("referenced_posts", []):
                q = P.get(r["id"])
                if not q:
                    parts.append(f"> Quoted post {r['id']} could not be loaded."); continue
                h = U.get(q.get("author_id"), {}).get("username") or (re.search(r"com/(\w+)/status/" + r["id"], json.dumps(t)) or [None, "i"])[1]
                head = "Replying to" if r["type"] == "replied_to" else "Quoting"
                qt = paras(strip_tco(full(q), q))
                s = f"> **{head} @{h}** (https://x.com/{h}/status/{r['id']})\n>\n" + "\n".join("> " + l if l else ">" for l in qt.split("\n"))
                if q.get("article"):
                    s += f"\n\n## Quoted X Article: {q['article'].get('title', '').strip()}\n\n" + article_md(q["article"].get("plain_text", ""))
                parts.append(s); imgs += media(q); links += [u["expanded_url"] for u in ext_links(q)]
            if links: parts.append("**Links in this post:**\n\n" + "\n".join("- " + l for l in dict.fromkeys(links)))
            body = "\n\n".join(p for p in parts if p.strip()); title = None
        imgs = [str(dl_image(u)) for u in dict.fromkeys(i for i in imgs if i)]
        n += 1
        out.append({"id": t["id"], "order": base_order - n + 1, "author": a["name"], "handle": a["username"], "url": turl,
                    "created_at": t["created_at"], "source_type": st_type, "body": body, "link_url": None, "images": imgs,
                    "title": title, "title_is_generated": title is None, "tags": [], "summary": ""})
    save_state(st)
    out.reverse()  # newest first, like the bookmark feed
    json.dump(out, open(LIB / "staging" / "daily" / f"{day}.draft.json", "w"), indent=1, ensure_ascii=False)
    todo = {e["id"]: {"needs_title": e["title"] is None, "source_type": e["source_type"], "author": e["author"],
                      "words": word_count(e["body"]), "body_start": e["body"][:1500]} for e in out}
    json.dump(todo, open(LIB / "staging" / "daily" / f"{day}.meta-todo.json", "w"), indent=1, ensure_ascii=False)
    for e in out: print(e["order"], e["id"], e["handle"] or e["author"], e["source_type"], word_count(e["body"]), len(e["images"]))
    if skipped: print("skipped so far:", json.dumps({k: v for k, v in skipped.items() if k in {x['id'] for x in new}}, ensure_ascii=False))


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "watermark": cmd_watermark(sys.argv[2])
    elif c == "refs-ids": cmd_refs_ids(sys.argv[2])
    elif c == "draft": cmd_draft(sys.argv[2])
    else: print(__doc__)
