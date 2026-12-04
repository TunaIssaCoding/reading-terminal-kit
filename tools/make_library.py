#!/usr/bin/env python3
"""Make a Reading Terminal library file from web pages, Substack and X posts. Standard Python 3.9+, no installs.

  python3 make_library.py add <url> [<url> ...]     add pages to the draft (library-draft.json)
        A Substack post adds that post. A Substack publication (https://name.substack.com) adds its latest
        free posts (--limit 10). An X post (https://x.com/<user>/status/<id>) adds the post's text.
        Any other page adds its main text. Headings, quotes, lists, links, images and footnotes are kept.
  python3 make_library.py add-file <file.md|.txt|.html> --title "..." [--url ...] [--author ...]
        Add text you already have (a paywalled post you can read, a PDF you extracted, your own notes).
  python3 make_library.py meta <id or number> --summary "..." --tags "domain, topic, topic" [--title "..."]
        Write the short metadata for one article (or edit library-draft.json directly).
  python3 make_library.py list                       show the draft and what still needs metadata
  python3 make_library.py finish                     check everything and write reading-library-<date>.json

Options for add: --limit N (posts per Substack publication), --collection library|papers|books.
Drop the finished file into Reading Terminal (or choose it with "Add a library file"). Adding a file twice is
safe: articles are matched by id (their address) and updated, never duplicated.
"""
import html, json, re, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

DRAFT = Path("library-draft.json")
UA = "Mozilla/5.0 (compatible; ReadingTerminalLibraryMaker/1.0)"
DOMAINS = ["psychology", "culture", "startups & business", "tech & ai", "politics & history", "writing & literature",
           "crypto", "living well", "philosophy & religion", "investing", "health & fitness", "education",
           "design & cities", "economics", "science"]


def fetch(url, accept="text/html,application/xhtml+xml,application/json,application/rss+xml;q=0.9,*/*;q=0.8"):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace"), response.geturl()
    except urllib.error.URLError as error:
        # Some Python installs (python.org builds on macOS) ship without root certificates: use the system's curl.
        if "CERTIFICATE_VERIFY_FAILED" not in str(error) or not shutil.which("curl"): raise
        done = subprocess.run(["curl", "-sSL", "-m", "30", "-A", UA, "-H", f"Accept: {accept}", "-w", "\n%{url_effective}", url],
                              capture_output=True, text=True, errors="replace")
        if done.returncode: raise
        body, _, final = done.stdout.rpartition("\n")
        return body, final or url


# ---------- HTML to Markdown ----------

class Markdown(HTMLParser):
    """A small HTML-to-Markdown converter that keeps the structure Reading Terminal shows."""
    DROP = {"script", "style", "noscript", "svg", "form", "button", "nav", "footer", "header", "aside", "iframe", "select", "template"}
    DROP_CLASSES = ("subscribe", "subscription-widget", "button-wrapper", "share", "paywall", "post-ufi", "comments")
    BLOCK = {"p", "div", "section", "article", "figure", "figcaption", "table", "tr", "main", "details", "summary"}
    VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr", "col", "area", "base", "embed", "track"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.stack, self.lists = base, [], [], []
        self.quote, self.pre, self.note_open = 0, 0, False

    @property
    def dropping(self):
        return any(kind == "drop" for _, kind in self.stack)

    def text(self, s):
        self.out.append(s)

    def block(self, gap="\n\n"):
        if self.note_open:  # the first block of a footnote stays on its "[^n]: " line
            self.note_open = False
            return
        current = "".join(self.out)
        if current.strip():
            self.out = [current.rstrip(" ") + gap + ("> " * self.quote)]

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.dropping:
            if tag not in self.VOID: self.stack.append((tag, None))
            return
        cls = (a.get("class") or "").lower()
        if tag in self.DROP or any(c in cls for c in self.DROP_CLASSES):
            if tag not in self.VOID: self.stack.append((tag, "drop"))
            return
        kind = None
        href = a.get("href") or ""
        if tag == "a":
            back = re.search(r"#(?:fnref|footnote-anchor)[-:]?(\d+)$", href)
            ref = re.search(r"#(?:fn|footnote)[-:]?(\d+)$", href)
            if back:  # Substack puts a numbered link before each footnote's text
                self.block(); self.text(f"[^{back.group(1)}]: "); self.note_open = True; kind = "drop"
            elif ref:
                self.text(f"[^{ref.group(1)}]"); kind = "drop"
            else:
                url = urllib.parse.urljoin(self.base, href) if href and not href.startswith(("#", "javascript:", "mailto:")) else ""
                if url: self.text("["); kind = ("link", url)
        elif tag == "li" and re.match(r"^(?:fn|footnote)[-:]?\d+$", a.get("id") or ""):
            number = re.search(r"\d+", a["id"]).group(0)
            self.block(); self.text(f"[^{number}]: "); self.note_open = True; kind = "note"
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.block(); self.text("#" * max(2, int(tag[1])) + " ")
        elif tag in self.BLOCK:
            self.block()
        elif tag == "blockquote":
            self.quote += 1; self.block()
            if not "".join(self.out).endswith("> "): self.text("> ")
        elif tag in ("ul", "ol"):
            self.block(); self.lists.append([tag, 0])
        elif tag == "li" and self.lists:
            self.lists[-1][1] += 1
            self.block("\n"); self.text("  " * (len(self.lists) - 1) + ("- " if self.lists[-1][0] == "ul" else f"{self.lists[-1][1]}. "))
        elif tag == "br":
            self.text("  \n" + "> " * self.quote)
        elif tag == "hr":
            self.block(); self.text("---"); self.block()
        elif tag == "img":
            src = a.get("src") or a.get("data-src") or ""
            if src and not src.startswith("data:"):
                self.text(f"![{(a.get('alt') or '').replace(']', '')}]({urllib.parse.urljoin(self.base, src)})")
        elif tag in ("strong", "b"): self.text("**")
        elif tag in ("em", "i"): self.text("*")
        elif tag == "pre": self.block(); self.text("```\n"); self.pre += 1
        elif tag == "code" and not self.pre: self.text("`")
        if tag not in self.VOID: self.stack.append((tag, kind))

    def handle_endtag(self, tag):
        if tag in self.VOID or tag not in (t for t, _ in self.stack): return
        while self.stack:
            open_tag, kind = self.stack.pop()
            dropped = self.dropping or kind == "drop"
            if not dropped: self.end_tag(open_tag, kind)
            if open_tag == tag: break

    def end_tag(self, tag, kind):
        if isinstance(kind, tuple): self.text(f"]({kind[1]})")
        elif kind == "note" or tag in ("h1", "h2", "h3", "h4", "h5", "h6") or tag in self.BLOCK: self.block()
        elif tag == "blockquote": self.quote = max(0, self.quote - 1); self.block()
        elif tag in ("ul", "ol"):
            if self.lists: self.lists.pop()
            self.block()
        elif tag in ("strong", "b"): self.text("**")
        elif tag in ("em", "i"): self.text("*")
        elif tag == "pre": self.text("\n```"); self.pre -= 1; self.block()
        elif tag == "code" and not self.pre: self.text("`")

    def handle_data(self, data):
        if self.dropping: return
        if self.pre: self.text(data); return
        data = re.sub(r"\s+", " ", data)
        if data.strip() or not "".join(self.out[-1:]).endswith((" ", "\n", "[", "> ")): self.text(data)

    def result(self):
        md = "".join(self.out)
        md = re.sub(r"\*\*(\s*)\*\*|(?<!\*)\*(\s+)\*(?!\*)", r"\1\2", md)  # empty emphasis
        md = re.sub(r"\[\s*\]\([^)]*\)", "", md)                           # empty links
        md = re.sub(r"\[(\s+)", r"\1[", md)
        md = re.sub(r"[ \t]+\n", "\n", md)
        md = re.sub(r"\n(?:> ?)+(?=\n)", "\n", md)                          # empty quote lines
        md = re.sub(r"\n{3,}", "\n\n", md)
        return md.strip()


def to_markdown(fragment, base):
    parser = Markdown(base)
    parser.feed(fragment)
    parser.close()
    return parser.result()


def meta(page, *names):
    for name in names:
        m = re.search(rf'<meta[^>]+(?:property|name)=["\']{re.escape(name)}["\'][^>]*content=["\']([^"\']*)', page, re.I) or \
            re.search(rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']{re.escape(name)}["\']', page, re.I)
        if m and m.group(1).strip(): return html.unescape(m.group(1).strip())
    return ""


def main_html(page):
    """The page's main text: <article>, else <main>, else <body>."""
    for tag in ("article", "main", "body"):
        m = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}>", page, re.S | re.I)
        if m: return m.group(1)
    return page


# ---------- sources ----------

def substack_post(url):
    parts = urllib.parse.urlparse(url)
    slug = re.search(r"/p/([^/?#]+)", parts.path).group(1)
    data = json.loads(fetch(f"{parts.scheme}://{parts.netloc}/api/v1/posts/{slug}", "application/json")[0])
    if data.get("audience") in ("only_paid", "founding") or not data.get("body_html"):
        raise ValueError("this post is for paid subscribers; copy its text into a file and use add-file")
    body = to_markdown(data["body_html"], url)
    if data.get("subtitle"): body = f"*{data['subtitle']}*\n\n{body}"
    pub = (data.get("publication") or {}).get("name") or next((pu["publication"]["name"] for b in data.get("publishedBylines") or []
           for pu in b.get("publicationUsers") or [] if (pu.get("publication") or {}).get("name")
           and pu["publication"].get("id") == data.get("publication_id")), None) or parts.netloc.split(".")[0]
    author = ", ".join(b.get("name", "") for b in data.get("publishedBylines") or []) or pub
    return {"id": data.get("canonical_url") or url, "url": data.get("canonical_url") or url, "title": data.get("title") or slug,
            "author": author, "created_at": data.get("post_date") or "", "source": "substack", "source_label": pub,
            "source_type": "substack", "body_markdown": body}


def substack_publication(url, limit):
    parts = urllib.parse.urlparse(url)
    feed = fetch(f"{parts.scheme}://{parts.netloc}/feed", "application/rss+xml,application/xml")[0]
    links = re.findall(r"<item>.*?<link>(.*?)</link>", feed, re.S)[:limit]
    entries, skipped = [], []
    for link in links:
        try: entries.append(substack_post(html.unescape(link.strip())))
        except Exception as error: skipped.append(f"{link.strip()}: {error}")
    return entries, skipped


def x_post(url):
    data = json.loads(fetch("https://publish.twitter.com/oembed?omit_script=1&dnt=1&url=" + urllib.parse.quote(url, safe=""), "application/json")[0])
    quote = re.search(r"<p[^>]*>(.*?)</p>", data.get("html", ""), re.S)
    text = to_markdown(quote.group(1) if quote else data.get("html", ""), url)
    handle = data.get("author_url", "").rstrip("/").rsplit("/", 1)[-1]
    date_text = re.findall(r">([A-Z][a-z]+ \d{1,2}, \d{4})</a>", data.get("html", ""))
    created = datetime.strptime(date_text[-1], "%B %d, %Y").strftime("%Y-%m-%dT00:00:00Z") if date_text else ""
    first = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text).split("\n")[0]
    return {"id": url.split("?")[0], "url": url.split("?")[0], "title": (first[:70].rsplit(" ", 1)[0] + "…") if len(first) > 70 else first or f"Post by @{handle}",
            "title_is_generated": True, "author": data.get("author_name", ""), "handle": f"@{handle}" if handle else "",
            "created_at": created, "source": "x", "source_label": "X post", "source_type": "x_post", "body_markdown": text}


def web_page(url):
    page, final = fetch(url)
    title = meta(page, "og:title", "twitter:title") or html.unescape(re.sub(r"\s+", " ", (re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I) or [None, url])[1])).strip()
    body = to_markdown(main_html(page), final)
    # Drop a site's trailing "Further reading" / "Related" list of other articles.
    body = re.sub(r"\n#+ (?:further reading|related(?: articles| posts)?|more from [^\n]+|read next|recommended|you might also like)\s*\n[\s\S]*$", "", body, flags=re.I)
    first_heading = re.match(r"#+ (.+)\n", body)
    if first_heading and first_heading.group(1).strip() == title: body = body[first_heading.end():].lstrip()
    site = meta(page, "og:site_name") or urllib.parse.urlparse(final).netloc.removeprefix("www.")
    return {"id": meta(page, "og:url") or final, "url": final, "title": title, "author": meta(page, "author", "article:author", "twitter:creator"),
            "created_at": meta(page, "article:published_time", "date", "pubdate"), "source": "web", "source_label": site,
            "source_type": "article", "body_markdown": body}


def from_url(url, limit):
    host, path = urllib.parse.urlparse(url).netloc.lower(), urllib.parse.urlparse(url).path
    if re.search(r"(^|\.)(x|twitter)\.com$", host) and "/status/" in path: return [x_post(url)], []
    if "/p/" in path and (host.endswith("substack.com") or "substack" in fetch(url)[0][:20000].lower()):
        return [substack_post(url)], []
    if host.endswith("substack.com") and path.strip("/") == "": return substack_publication(url, limit)
    return [web_page(url)], []


# ---------- draft ----------

def load():
    return json.loads(DRAFT.read_text()) if DRAFT.exists() else []


def save(entries):
    DRAFT.write_text(json.dumps(entries, indent=1, ensure_ascii=False))


def option(args, name, default=None):
    return args[args.index(name) + 1] if name in args else default


def add(args):
    limit, collection = int(option(args, "--limit", 10)), option(args, "--collection")
    urls = [a for i, a in enumerate(args) if a.startswith("http") and (i == 0 or args[i - 1] not in ("--limit", "--collection"))]
    entries, known = load(), {e["id"] for e in load()}
    for url in urls:
        try:
            found, skipped = from_url(url, limit)
        except Exception as error:
            print(f"skipped {url}: {error}"); continue
        for e in found:
            if collection: e["collection"] = collection
            e.setdefault("summary", ""); e.setdefault("tags", [])
            if e["id"] in known: print(f"already in the draft: {e['title']}"); continue
            known.add(e["id"]); entries.append(e)
            print(f"added: {e['title']} ({len(e['body_markdown'].split())} words)")
        for s in skipped: print("skipped", s)
    save(entries)


def add_file(args):
    path = Path(args[0]); text = path.read_text(errors="replace")
    body = to_markdown(main_html(text), option(args, "--url", "")) if path.suffix.lower() in (".html", ".htm") else text.strip()
    title = option(args, "--title") or path.stem.replace("-", " ").replace("_", " ").title()
    entry = {"id": option(args, "--url") or f"file:{path.name}", "url": option(args, "--url", ""), "title": title,
             "author": option(args, "--author", ""), "created_at": "", "source": "added", "source_label": option(args, "--source", "Added by hand"),
             "source_type": option(args, "--type", "article"), "summary": "", "tags": [], "body_markdown": body}
    if option(args, "--collection"): entry["collection"] = option(args, "--collection")
    entries = [e for e in load() if e["id"] != entry["id"]] + [entry]
    save(entries); print(f"added: {title} ({len(body.split())} words)")


def find(entries, key):
    if key.isdigit() and 1 <= int(key) <= len(entries): return entries[int(key) - 1]
    return next((e for e in entries if e["id"] == key), None)


def set_meta(args):
    entries = load(); e = find(entries, args[0])
    if not e: sys.exit(f"no article {args[0]!r}; run list")
    if option(args, "--summary") is not None: e["summary"] = option(args, "--summary").strip()
    if option(args, "--tags") is not None: e["tags"] = [t.strip().lower() for t in option(args, "--tags").split(",") if t.strip()][:3]
    if option(args, "--title"): e["title"] = option(args, "--title"); e["title_is_generated"] = True
    save(entries); print("saved:", e["title"])


def problems(e):
    out = []
    if not e.get("body_markdown", "").strip(): out.append("no text")
    if not e.get("summary"): out.append("needs a summary")
    elif len(e["summary"]) > 280: out.append("summary over 280 characters")
    if not e.get("tags"): out.append("needs tags")
    elif e["tags"][0] not in DOMAINS: out.append(f"first tag should be one of: {', '.join(DOMAINS)}")
    return out


def show(args=None):
    entries = load()
    for i, e in enumerate(entries, 1):
        p = problems(e)
        print(f"{i:>3}. {e['title'][:70]}  [{e.get('source_label', '')}]" + (f"  <- {', '.join(p)}" if p else ""))
    print(f"{len(entries)} articles, {sum(1 for e in entries if problems(e))} need attention")


def finish(args):
    entries = load()
    hard = [(e["title"], "no text") for e in entries if not e.get("body_markdown", "").strip()]
    if hard: sys.exit("fix these first: " + "; ".join(f"{t}: {p}" for t, p in hard))
    soft = sum(1 for e in entries if problems(e))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for e in entries: e.setdefault("added_at", now)
    out = Path(f"reading-library-{date.today().isoformat()}.json")
    out.write_text(json.dumps({"format": "reading-terminal-library", "version": 1, "library": entries}, ensure_ascii=False))
    print(f"wrote {out} with {len(entries)} articles" + (f" ({soft} still without full metadata; they import fine)" if soft else ""))


if __name__ == "__main__":
    command, rest = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    {"add": add, "add-file": add_file, "meta": set_meta, "list": show, "finish": finish}.get(command, lambda a: print(__doc__))(rest)
