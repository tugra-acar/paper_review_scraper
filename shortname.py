import re

_STOPWORDS = {"a", "an", "the", "of", "by"}


def _tokens(title):
    raw = re.split(r"[\s\-]+", title.strip())
    tokens = []
    for t in raw:
        cleaned = re.sub(r"^[^\w]+|[^\w]+$", "", t, flags=re.UNICODE)
        if not cleaned:
            continue
        if cleaned.lower() in _STOPWORDS:
            continue
        tokens.append(cleaned)
    return tokens


def title_initials(title, n=3):
    tokens = _tokens(title)[:n]
    return "".join(t[0].upper() for t in tokens)


def surname_from_author(first_author):
    parts = first_author.strip().split()
    return parts[-1].lower() if parts else "unknown"


def generate(first_author, year, title, existing=None):
    """existing: iterable of already-used shortnames (lowercased comparison for the base,
    case-sensitive for the final suffix) to avoid collisions."""
    base = f"{surname_from_author(first_author)}{int(year)}{title_initials(title)}"
    if not existing:
        return base
    existing = set(existing)
    if base not in existing:
        return base
    for suffix in "bcdefghijklmnopqrstuvwxyz":
        candidate = f"{base}{suffix}"
        if candidate not in existing:
            return candidate
    raise ValueError(f"Could not generate a unique shortname for base '{base}'")
