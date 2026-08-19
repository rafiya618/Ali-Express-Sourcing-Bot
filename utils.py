"""
Small parsing helpers for pulling ratings / review counts / prices out of
raw, messy text scraped from AliExpress pages.

Kept isolated from scraper.py so that when AliExpress tweaks its markup
(they do this often) you mostly just need to fix scraper.py's selectors,
not this parsing logic.
"""

import re
from typing import Optional


_RATING_RE = re.compile(r"\b([0-5](?:\.\d)?)\s*(?:/\s*5|stars?|out of 5)?\b")
_REVIEW_COUNT_RE = re.compile(
    r"(\d[\d,]*)\s*(?:reviews?|ratings?|sold)", re.IGNORECASE
)
_ORDERS_RE = re.compile(r"(\d[\d,]*\.?\d*)\s*[kK]?\+?\s*(?:orders?|sold)", re.IGNORECASE)


def parse_rating(text: str) -> Optional[float]:
    """Extract a 0-5 star rating from arbitrary text.

    Looks for patterns like '4.8', '4.8 out of 5', '4.8/5', '4.8 stars'.
    Returns None if nothing plausible is found.
    """
    if not text:
        return None
    for match in _RATING_RE.finditer(text):
        try:
            value = float(match.group(1))
        except ValueError:
            continue
        if 0.0 <= value <= 5.0:
            return value
    return None


def parse_review_count(text: str) -> Optional[int]:
    """Extract a review/rating count like '1,234 reviews' -> 1234."""
    if not text:
        return None
    match = _REVIEW_COUNT_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        return int(raw)
    except ValueError:
        return None


def parse_orders(text: str) -> Optional[int]:
    """Extract an 'orders sold' figure. Handles '2k+ sold' -> 2000."""
    if not text:
        return None
    match = _ORDERS_RE.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    multiplier = 1000 if "k" in text.lower() else 1
    try:
        return int(float(raw) * multiplier)
    except ValueError:
        return None


def clean_title(title: str) -> str:
    """Collapse whitespace for use as a search query."""
    return re.sub(r"\s+", " ", (title or "")).strip()


_PRICE_RE = re.compile(r"(US\s?\$|\$|€|£)\s?([\d,]+\.?\d*)")


def parse_price(text: str) -> Optional[str]:
    """Extract a price like '$12.99' or 'US $12.99' from arbitrary text.

    Returns the price as a display string (e.g. '$12.99'), or None if no
    price-looking pattern is found. Kept as a string (not a float) since
    AliExpress often shows a price *range* ("$12.99 - $15.99") and we want
    to preserve that rather than silently picking one number.
    """
    if not text:
        return None
    match = _PRICE_RE.search(text)
    if not match:
        return None
    symbol, amount = match.groups()
    symbol = "$" if "$" in symbol else symbol
    return f"{symbol}{amount}"