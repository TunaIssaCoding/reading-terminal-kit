"""Shared helpers for the reading-library intake scripts.

Library layout (local workshop, config "workshop"):
  library.json  records incl. body_markdown; pdf_path "pdf/<slug>.pdf"; images "images/<file>"
  html/<slug>.html, pdf/<slug>.pdf, images/<sha16>.<ext>
Publishing copies to the reading-data clone (see sync_repo.py).
Every path that writes a record goes through add_record()/replace_record(), which call v2_fields.apply_v2.
"""
import fcntl, hashlib, html, json, math, os, re, subprocess, tempfile, unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from config import CFG
from v2_fields import apply_v2

LIB = Path(CFG["workshop"])
HERE = Path(__file__).resolve().parent
REPO = Path(CFG["data_repo"])
STATE = LIB / "state.json"

# Publications you pay for: {"source-key": "Publication name"} and {"host": "source-key"}. Paywalled posts from
# these are queued for a signed-in capture instead of being skipped.
PAID_PUBLICATIONS = CFG["paid_publications"]
PAID_HOSTS = CFG["paid_hosts"]
WORKSHOP_DIRS = ("images", "html", "pdf", "raw", "raw/daily", "raw/essays", "staging", "staging/daily",
                 "staging/shared", "staging/summaries", "staging/transcribe")


def ensure_workshop():
    for d in WORKSHOP_DIRS: (LIB / d).mkdir(parents=True, exist_ok=True)
    if not (LIB / "library.json").exists(): (LIB / "library.json").write_text("[]\n")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_state():
    return json.load(open(STATE)) if STATE.exists() else {}


def save_state(st):
    tmp = STATE.with_suffix(".tmp"); json.dump(st, open(tmp, "w"), indent=1); os.replace(tmp, STATE)


def slugify(t, maxlen=60):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"['’]", "", t)
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > maxlen:
        t = t[:maxlen].rsplit("-", 1)[0] if "-" in t[:maxlen] else t[:maxlen]
    return t or "untitled"


def curl(url, out=None, timeout=40):
    args = ["curl", "-sSL", "-m", str(timeout), "-A", "Mozilla/5.0 (X11; Linux x86_64) Chrome/130 Safari/537.36"]
    if out:
        r = subprocess.run(args + ["-o", str(out), "-w", "%{http_code}", url], capture_output=True, text=True)
        return r.stdout.strip()
    return subprocess.run(args + [url], capture_output=True, text=True).stdout


def dl_image(u):
    ext = ".png" if ".png" in u.lower() else ".jpg"
    fn = LIB / "images" / (hashlib.sha1(u.encode()).hexdigest()[:16] + ext)
    if not (fn.exists() and fn.stat().st_size > 0):
        code = curl(u, fn, 60)
        if code != "200":
            fn.unlink(missing_ok=True); raise RuntimeError(f"image {u} -> {code}")
    return fn


def word_count(md):
    return len(re.findall(r"\S+", re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md or "")))


def fmt_date(iso, with_time):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if with_time:
        return d.astimezone(ZoneInfo(CFG["timezone"])).strftime("%-d %b %Y, %H:%M %Z")
    return d.strftime("%-d %b %Y")


_PW = {}


def pdf_print(html_path, pdf_path):
    """Print with Chrome through Playwright (config "chrome_channel": "chrome" = system Chrome, "" = bundled Chromium)."""
    if "page" not in _PW:
        from playwright.sync_api import sync_playwright
        _PW["pw"] = sync_playwright().start()
        _PW["browser"] = _PW["pw"].chromium.launch(channel=CFG["chrome_channel"] or None, args=["--allow-file-access-from-files"])
        _PW["page"] = _PW["browser"].new_page()
    pg = _PW["page"]
    pg.goto(f"file://{html_path}", wait_until="load", timeout=120000)
    try:
        pg.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    pg.pdf(path=str(pdf_path), format="A4", prefer_css_page_size=True, print_background=True)


def render(rec, body_md, cover=None, extra_images=()):
    """Write html/<slug>.html and pdf/<slug>.pdf with headless Chrome. Returns {ok, pages, coverage}.
    With config "pdf": false, nothing is rendered and the record gets no pdf_path."""
    if not CFG["pdf"]:
        return {"ok": True, "pages": 0, "coverage": 1.0}
    import markdown
    slug = rec["slug"]; st = rec["source_type"]; tweetish = st in ("tweet", "thread", "x_article")
    exts = ["extra", "sane_lists"] + (["nl2br"] if tweetish else [])
    if tweetish:  # "#1 2 3" in a tweet is a hashtag/number, not a heading
        body_md = re.sub(r"(?m)^#(?=[^#\s])", r"\\#", body_md)
    body_html = markdown.markdown(body_md.replace("](assets/images/", f"](file://{LIB}/images/"), extensions=exts)
    who = rec["author"] + (f" ({rec['handle'] if rec['handle'].startswith('@') else '@' + rec['handle']})" if rec.get("handle") else "")
    rows = [f'<div class="row"><span class="kind">{html.escape(st)}</span> &nbsp;<strong>{html.escape(who)}</strong></div>',
            f'<div class="row">{fmt_date(rec["created_at"], tweetish)} · about {max(1, math.ceil(rec["words"] / 230))} min read · {rec["words"]} words</div>',
            f'<div class="row">{"Post" if tweetish else "Source"}: <a href="{html.escape(rec["url"])}">{html.escape(rec["url"])}</a></div>',
            f'<div class="row tags">Tags: {html.escape(", ".join(rec["tags"]))}</div>']
    parts = [f'<div class="header"><h1>{html.escape(rec["title"])}</h1><div class="meta">{"".join(rows)}</div></div>',
             f'<div class="summary"><strong>Summary.</strong> {html.escape(rec["summary"])}</div>']
    if cover:
        parts.append(f'<figure><img src="file://{cover}" alt="Cover image"></figure>')
    parts.append(f'<div class="body">{body_html}</div>')
    if extra_images:
        figs = "".join(f'<figure><img src="file://{p}" alt="Image {i}"><figcaption>Image {i}</figcaption></figure>' for i, p in enumerate(extra_images, 1))
        parts.append(f'<div class="images"><h2>Images</h2>{figs}</div>')
    parts.append(f'<div class="footer-note">Reading library · {slug}.pdf · {"bookmark #" + str(rec.get("bookmarked_order")) if tweetish else st}</div>')
    css = (HERE / "pdf_style.css").read_text()
    doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(rec["title"])}</title><style>{css}</style></head><body>\n' + "\n".join(parts) + "\n</body></html>"
    hp = LIB / "html" / f"{slug}.html"; pp = LIB / "pdf" / f"{slug}.pdf"
    hp.write_text(doc)
    pdf_print(hp, pp)
    if not pp.exists() or pp.stat().st_size == 0:
        return {"ok": False, "pages": 0, "coverage": 0}
    pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pp)], capture_output=True, text=True).stdout).group(1))
    txt = subprocess.run(["pdftotext", str(pp), "-"], capture_output=True, text=True).stdout.lower()
    norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
    pdf_norm = norm(txt)
    words = [w for w in re.findall(r"[A-Za-z0-9]{4,}", re.sub(r"\]\([^)]*\)|https?://\S+", "", body_md))]
    cov = round(sum(1 for w in words if norm(w) in pdf_norm) / len(words), 4) if words else 1.0
    return {"ok": True, "pages": pages, "coverage": cov}


class LibraryLock:
    """Exclusive lock around read-modify-write of library.json."""
    def __enter__(self):
        self.fh = open(LIB / ".library.lock", "w"); fcntl.flock(self.fh, fcntl.LOCK_EX)
        self.lib = json.load(open(LIB / "library.json")); return self.lib

    def save(self):
        tmp = LIB / "library.json.tmp"
        with open(tmp, "w") as f:
            json.dump(self.lib, f, ensure_ascii=False, indent=2)
        os.replace(tmp, LIB / "library.json")

    def __exit__(self, *a):
        self.fh.close()


def unique_slug(title, lib):
    slugs = {r["slug"] for r in lib}; base = slugify(title); s = base; k = 2
    while s in slugs:
        s = f"{base}-{k}"; k += 1
    return s


def next_order(lib, followed=True):
    if followed:
        return max([r["bookmarked_order"] for r in lib if r["bookmarked_order"] >= 100000] + [100000]) + 1
    return min([r["bookmarked_order"] for r in lib if r["bookmarked_order"] < 100000] + [0]) - 1


def make_record(e, lib, rendered, images):
    """e: dict with id, slug, title, title_is_generated, author, handle, url, created_at, source_type, source,
    words, tags, summary, body_markdown, link_url, bookmarked_order, plus optional publication/via/via_tweet/full_text_from."""
    from domains import normalize_tags
    e["tags"] = normalize_tags(e["tags"])
    assert 1 <= len(e["tags"]) <= 3 and e["summary"].strip(), (e["id"], "tags/summary required")
    rec = {k: e[k] for k in ("id", "slug", "title", "title_is_generated", "author", "handle", "url", "created_at",
                             "bookmarked_order", "source_type")}
    rec["source"] = e.get("source") or "x-bookmarks"
    for k in ("publication",):
        if e.get(k) is not None: rec[k] = e[k]
    rec.update({"words": e["words"], "tags": e["tags"], "summary": e["summary"],
                "images": [os.path.relpath(p, LIB) for p in images], "body_markdown": e["body_markdown"],
                "status": "unread", "starred": False, "status_changed_at": e["created_at"], "link_url": e.get("link_url"),
                "read_minutes": max(1, math.ceil(e["words"] / 230))})
    if rendered.get("pages"):
        rec.update({"pdf_path": f"pdf/{e['slug']}.pdf", "pdf_pages": rendered["pages"], "pdf_text_coverage": rendered["coverage"]})
    for k in ("full_text_from", "via", "via_tweet", "thread_posts"):
        if e.get(k): rec[k] = e[k]
    return apply_v2(rec, rec["body_markdown"], now_iso())


def add_records(recs, replace=False):
    """Append (or, with replace=True, replace by id keeping slug/status/starred) under the lock. Returns slugs written."""
    out = []
    lk = LibraryLock(); lib = lk.__enter__()
    try:
        by_id = {r["id"]: i for i, r in enumerate(lib)}
        for rec in recs:
            if rec["id"] in by_id:
                if not replace: continue
                old = lib[by_id[rec["id"]]]
                for k in ("slug", "status", "starred", "status_changed_at", "added_at", "bookmarked_order"):
                    if k in old: rec[k] = old[k]
                lib[by_id[rec["id"]]] = rec
            else:
                lib.append(rec)
            out.append(rec["slug"])
        lk.save()
    finally:
        lk.__exit__()
    return out


def search_text(md):
    from v2_fields import plain_text
    return plain_text(md).lower().replace("_", " ")[:30000]
