"""Library fields the app relies on: source, source_label, added_at, read_minutes, lede.
Plain code only: no model calls. Title, tags and summary come from the bot's metadata step.
"""
import math
import re

from config import CFG

# Human names for source keys (config "source_labels"). Unknown keys fall back to the key itself.
SOURCE_LABELS = {"x-bookmarks": "X bookmark", **CFG["source_labels"]}

LEDE_LEN = 300


def source_label(rec):
    src = rec.get("source")
    # Substack swaps came from X bookmarks but carry their own publication name.
    if src == "x-bookmarks" and rec.get("source_type") == "substack" and rec.get("publication"):
        return rec["publication"]
    return SOURCE_LABELS.get(src, src or "")


def read_minutes(rec):
    rm = rec.get("read_minutes")
    if isinstance(rm, int) and rm >= 1:
        return rm
    return max(1, math.ceil((rec.get("words") or 0) / 230))


_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")


def plain_text(md, title=""):
    lines = []
    in_code = False
    for line in (md or "").splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s:
            continue
        if re.fullmatch(r"[-*_=]{3,}", s):
            continue
        s = re.sub(r"^#{1,6}\s*", "", s)
        s = re.sub(r"^(>\s*)+", "", s)
        s = re.sub(r"^([-*+]|\d+\.)\s+", "", s)
        s = _IMG.sub("", s)
        s = _LINK.sub(r"\1", s)
        s = _HTML.sub("", s)
        s = re.sub(r"(\*\*|__|\*|_|`)", "", s)
        s = s.strip()
        if not s:
            continue
        if not lines and title and s.lower() == title.strip().lower():
            continue  # body repeats the title as a heading
        lines.append(s)
    text = " ".join(lines)
    text = _URL.sub("", text).replace("[embedded post]", "")
    return re.sub(r"\s+", " ", text).strip()


def make_lede(body, title=""):
    """First ~300 chars of the body as plain text, cut at a word boundary, ending with an ellipsis.
    Bodies shorter than the limit are returned whole, without an ellipsis."""
    text = plain_text(body, title)
    if len(text) <= LEDE_LEN:
        return text
    cut = text[:LEDE_LEN + 1]
    sp = cut.rfind(" ")
    cut = cut[:sp] if sp > LEDE_LEN * 0.6 else text[:LEDE_LEN]
    return cut.rstrip(" ,;:.-\u2013\u2014") + "\u2026"


def apply_v2(rec, body, added_at):
    """Add the v2 fields to one record in place (G1 for new items, B1 for old).
    Never touches id, slug, title, tags or summary."""
    if not rec.get("source"):
        rec["source"] = "x-bookmarks"
    rec.setdefault("added_at", added_at)
    rec["source_label"] = source_label(rec)
    rec["read_minutes"] = read_minutes(rec)
    # No body text (image-only posts): fall back to the summary, cut the same way.
    rec["lede"] = make_lede(body, rec.get("title", "")) or make_lede(rec.get("summary", ""))
    # Legacy fields: the app reads them once to seed your reading state.
    rec.setdefault("status", "unread")
    rec.setdefault("starred", False)
    rec.setdefault("status_changed_at", rec.get("created_at"))
    return rec
