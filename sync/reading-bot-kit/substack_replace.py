#!/usr/bin/env python3
"""Substack (and beehiiv) helpers: fetch a post, apply the paywall rule, convert to markdown.

Rules:
- A bookmark that links a FREE Substack post is stored as the full post (same id and slug as the tweet item
  would have had; source_type "substack"; source_label = publication name; via_tweet = the tweet URL).
- A bookmark that only links a PAYWALLED post is skipped, unless the publication is one you pay for
  (config "paid_hosts"), in which case it is queued in staging/<source>-paid-todo.json for a signed-in capture.
  Never click any Substack subscribe/upgrade/payment button.
CLI: substack_replace.py check <url>     -> prints the paywall status and title
"""
import json, re, sys
from urllib.parse import urlparse

from common import LIB, PAID_HOSTS, curl, dl_image

PAYWALL_MARKERS = ("paywall", "This post is for paid subscribers", "This post is for paying subscribers",
                   "Subscribe to continue reading", "Upgrade to paid", "Keep reading with a 7-day free trial")


def post_slug(url):
    m = re.search(r"/p/([^/?#]+)", url)
    return m.group(1) if m else None


def fetch_substack(url):
    """Return the post JSON from the Substack API, or None if the host is not Substack."""
    slug = post_slug(url)
    if not slug: return None
    host = urlparse(url).netloc
    raw = curl(f"https://{host}/api/v1/posts/{slug}")
    try:
        d = json.loads(raw)
    except Exception:
        return None
    return d if isinstance(d, dict) and "audience" in d and "title" in d else None


def paywall_status(post):
    """'free' | 'paid'. Rule-based: audience, body present, word count, paywall markers."""
    from bs4 import BeautifulSoup
    aud = post.get("audience")
    body = post.get("body_html") or ""
    if aud in ("only_paid", "founding"): return "paid"
    if not body.strip(): return "paid"
    text = BeautifulSoup(body, "html.parser").get_text(" ")
    words = len(text.split()); wc = post.get("wordcount") or 0
    if any(m.lower() in body.lower() for m in PAYWALL_MARKERS) and (not wc or words < 0.85 * wc): return "paid"
    # Preview-only bodies (e.g. "only_subscribers" posts read without a login) stop well short of the word count.
    if wc and words < 0.85 * wc: return "paid"
    return "free"


def html_to_md(body_html, images_out):
    from bs4 import BeautifulSoup
    from markdownify import markdownify
    soup = BeautifulSoup(body_html, "html.parser")
    for sel in ("div.subscription-widget-wrap", "div.subscribe-widget", "p.button-wrapper", "div.captioned-button-wrap",
                "div.embedded-post-wrap", "div.paywall", "form", "script", "style", "button", "svg"):
        for el in soup.select(sel):
            if "embedded-post" in sel:
                el.replace_with(soup.new_string("[embedded post]"))
            else:
                el.decompose()
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        if not src.startswith("http"):
            img.decompose(); continue
        try:
            fn = dl_image(src); images_out.append(fn)
            img["src"] = f"assets/images/{fn.name}"
            for a in ("srcset", "width", "height", "style", "class", "data-attrs"):
                if a in img.attrs: del img[a]
        except Exception:
            img.decompose()
    md = markdownify(str(soup), heading_style="ATX", bullets="-", strip=["picture", "source"])
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.replace("\u00a0", " ").strip()


def substack_entry(url):
    """Return (status, post, body_md, images) for a Substack URL; body None unless free."""
    p = fetch_substack(url)
    if p is None: return ("not-substack", None, None, [])
    st = paywall_status(p)
    if st != "free": return (st, p, None, [])
    imgs = []
    body = html_to_md(p["body_html"], imgs)
    if p.get("subtitle") and not body.startswith(p["subtitle"][:50]):
        body = f"*{p['subtitle']}*\n\n" + body
    return ("free", p, body, imgs)


def publication_name(post):
    if (post.get("publication") or {}).get("name"): return post["publication"]["name"]
    pid = post.get("publication_id")
    for b in post.get("publishedBylines") or []:
        for pu in b.get("publicationUsers") or []:
            pb = pu.get("publication") or {}
            if pb.get("name") and (pid is None or pb.get("id") == pid): return pb["name"]
    for b in post.get("publishedBylines") or []:
        for pu in b.get("publicationUsers") or []:
            if (pu.get("publication") or {}).get("name"): return pu["publication"]["name"]
    return None


def paid_source_for(url):
    return PAID_HOSTS.get(urlparse(url).netloc)


def queue_paid(source, item):
    """Append to staging/<source>-paid-todo.json if not already there."""
    f = LIB / "staging" / f"{source}-paid-todo.json"
    q = json.load(open(f)) if f.exists() else []
    if any(x["url"].rstrip("/") == item["url"].rstrip("/") for x in q): return False
    q.append(item); json.dump(q, open(f, "w"), indent=1, ensure_ascii=False); return True


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        p = fetch_substack(sys.argv[2])
        print("not substack" if p is None else f"{paywall_status(p)}\t{p.get('audience')}\t{p['title']}")
    else:
        print(__doc__)
