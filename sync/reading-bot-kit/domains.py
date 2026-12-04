"""First-tag domains. Keep DOMAINS and bot/meta.json `domains` the same; edit both to suit your reading.
LEGACY maps common older tag names to a domain; normalize_tags() applies it to tag 1."""

DOMAINS = ["psychology", "culture", "startups & business", "tech & ai", "politics & history", "writing & literature",
           "crypto", "living well", "philosophy & religion", "investing", "health & fitness", "education",
           "design & cities", "economics", "science"]
SWITCH_AT = "1970-01-01T00:00:00Z"  # every record must use DOMAINS
LEGACY = {
    "ai": "tech & ai", "architecture": "design & cities", "behavioral psychology": "psychology",
    "business": "startups & business", "careers": "startups & business", "crypto": "crypto", "culture": "culture",
    "defi": "crypto", "design": "design & cities", "economics": "economics", "education": "education",
    "finance": "investing", "fitness": "health & fitness", "growth": "startups & business", "health": "health & fitness",
    "history": "politics & history", "investing": "investing", "lifestyle": "living well",
    "literature": "writing & literature", "macro": "investing", "markets": "investing",
    "philosophy": "philosophy & religion", "politics": "politics & history", "productivity": "living well",
    "programming": "tech & ai", "quant finance": "investing", "religion": "philosophy & religion", "science": "science",
    "social psychology": "psychology", "software engineering": "tech & ai", "startups": "startups & business",
    "tech": "tech & ai", "urbanism": "design & cities", "writing": "writing & literature",
}


def normalize_tags(tags):
    """Map an old first tag to its new domain; drop a later tag that then duplicates it."""
    if not tags: return tags
    first = LEGACY.get(tags[0].strip().lower(), tags[0].strip().lower())
    rest = [t for t in tags[1:] if t != first]
    return [first] + rest[:2]
