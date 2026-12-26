"""Turn place names into lookup keys, so "Saint Louis", "St. Louis" and the
Census name "St. Louis city" all map to the same key."""

import re

# Census names end with a legal description ("Abbeville city", "Big Cabin town").
_CENSUS_SUFFIX = re.compile(
    r"\s+(city and borough|consolidated government|unified government|metropolitan government"
    r"|metro government|urban county|charter township|township|city|town|village|cdp|borough"
    r"|municipality|plantation|ccd)$"
)
_ABBREVIATIONS = [
    (re.compile(r"\b(saint|sainte|st|ste)\b\.?"), "st"),
    (re.compile(r"\b(fort|ft)\b\.?"), "ft"),
    (re.compile(r"\b(mount|mt)\b\.?"), "mt"),
]
_NON_ALPHANUMERIC = re.compile(r"[^a-z0-9]")


def search_key(name: str) -> str:
    """Normalise a place name: lowercase, no suffix, common abbreviations, no punctuation."""
    key = re.sub(r"\(.*?\)", "", name.lower()).strip()
    previous = None
    while previous != key:  # suffixes can stack: "... metropolitan government (balance)"
        previous = key
        key = _CENSUS_SUFFIX.sub("", key).strip()
    for pattern, replacement in _ABBREVIATIONS:
        key = pattern.sub(replacement, key)
    return _NON_ALPHANUMERIC.sub("", key)


def search_keys_for_census_name(name: str) -> list[str]:
    """All keys a Census place should be findable by.

    Consolidated cities have hyphenated names ("Nashville-Davidson metropolitan
    government (balance)"), so the part before the hyphen is added as an alias.
    """
    keys = [search_key(name)]
    if "-" in name:
        keys.append(search_key(name.split("-")[0]))
    return [key for key in dict.fromkeys(keys) if key]
