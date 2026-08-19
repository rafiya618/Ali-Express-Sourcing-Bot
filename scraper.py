"""
AliExpressScraper: given a product title, searches AliExpress, gathers the
top candidate listings, checks product (customer) rating and review count
against the thresholds in config.py, and returns the best match — along
with its price and number sold.

IMPORTANT — READ THIS
----------------------------------------------------------------------------
AliExpress is a large, actively-defended e-commerce site. Its HTML/CSS
class names change frequently, it uses heavy client-side rendering, and it
may show CAPTCHAs, login walls, or A/B-tested layouts to automated traffic.
This script is written to be as resilient as practical:

  * It avoids relying on brittle auto-generated class names (e.g.
    "_18_8Gy", "search-card-item--xyz123") wherever possible, and instead
    finds product cards via their href pattern (`/item/<id>.html`) and then
    reads the *text* inside each card, parsing rating/review numbers out of
    that text with regex (see utils.py).
  * It has a couple of fallback selector strategies for the store/supplier
    rating, since that markup varies between store-page layouts.

Even so: if AliExpress changes its site, this WILL eventually need
selector updates. Search this file for "TODO" / "SELECTOR" comments -
those are the spots most likely to need adjustment. Run with
HEADLESS = False (default) and use Playwright Inspector
(`PWDEBUG=1 python main.py`) to re-discover selectors quickly if scraping
stops working.

Also note: scraping AliExpress may be against their Terms of Service.
This script is provided for educational / personal-research automation.
Use reasonable delays (already built in), don't run it at high volume, and
review AliExpress's ToS / robots.txt before using this in production or at
scale. Consider AliExpress's official Affiliate/Dropshipping APIs for a
supported, ToS-compliant alternative if you plan to run this regularly or
commercially.
----------------------------------------------------------------------------
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import List, Optional

from playwright.sync_api import (
    BrowserContext,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

import config
from utils import clean_title, parse_orders, parse_price, parse_rating, parse_review_count


@dataclass
class ProductCandidate:
    title: str
    url: str
    rating: Optional[float] = None
    review_count: Optional[int] = None
    orders: Optional[int] = None
    price: Optional[str] = None

    def passes_filters(self) -> bool:
        if self.rating is None or self.rating < config.MIN_PRODUCT_RATING:
            return False
        if self.review_count is None or self.review_count < config.MIN_REVIEW_COUNT:
            return False
        return True

    def score(self) -> float:
        """Simple composite score used to rank multiple passing candidates.
        Favors higher rating first, then higher review count."""
        rating_component = (self.rating or 0) * 20
        review_component = min((self.review_count or 0), 5000) / 50
        return rating_component + review_component


@dataclass
class SearchResult:
    query: str
    best: Optional[ProductCandidate] = None
    checked: List[ProductCandidate] = field(default_factory=list)
    status: str = "not_found"  # not_found | found | error


class AliExpressScraper:
    def __init__(self) -> None:
        self._playwright = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        self._playwright = sync_playwright().start()
        launch_kwargs = dict(
            user_data_dir=config.USER_DATA_DIR,
            headless=config.HEADLESS,
            executable_path=config.BRAVE_EXECUTABLE_PATH,
            slow_mo=config.SLOW_MO_MS,
            args=[
                "--disable-blink-features=AutomationControlled",
            ],
            viewport={"width": 1400, "height": 900},
        )
        self._context = self._playwright.chromium.launch_persistent_context(**launch_kwargs)
        # Hide the most obvious automation fingerprint.
        self._context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        )
        self._page = self._context.new_page()

    def close(self) -> None:
        if self._context:
            self._context.close()
        if self._playwright:
            self._playwright.stop()

    def __enter__(self) -> "AliExpressScraper":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def find_best_product(self, title: str) -> SearchResult:
        query = clean_title(title)
        result = SearchResult(query=query)
        if not query:
            result.status = "error"
            return result

        try:
            candidates = self._search(query)
        except PlaywrightTimeoutError:
            result.status = "error"
            return result

        if not candidates:
            result.status = "not_found"
            return result

        passing: List[ProductCandidate] = []
        for candidate in candidates[: config.MAX_CANDIDATES_TO_CHECK]:
            try:
                self._enrich_from_product_page(candidate)
            except PlaywrightTimeoutError:
                # Skip candidates whose product page fails to load in time.
                continue
            result.checked.append(candidate)
            if candidate.passes_filters():
                passing.append(candidate)

        if passing:
            passing.sort(key=lambda c: c.score(), reverse=True)
            result.best = passing[0]
            result.status = "found"
        else:
            result.status = "not_found"

        return result

    # ------------------------------------------------------------------
    # Internal steps
    # ------------------------------------------------------------------
    def _search(self, query: str) -> List[ProductCandidate]:
        page = self._page
        url = config.SEARCH_URL_TEMPLATE.format(query=query.replace(" ", "+"))
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        self._dismiss_popups(page)

        # Give the results grid time to hydrate (AliExpress renders results
        # client-side after the initial HTML load).
        try:
            page.wait_for_selector("a[href*='/item/']", timeout=20000)
        except PlaywrightTimeoutError:
            return []

        # Scroll a bit to trigger lazy-loaded cards / images.
        for _ in range(3):
            page.mouse.wheel(0, 1800)
            page.wait_for_timeout(600)

        # SELECTOR: product cards are identified by their link href pattern
        # rather than a specific class, since AliExpress's card class names
        # are auto-generated / unstable.
        anchors = page.locator("a[href*='/item/']")
        count = anchors.count()

        seen_urls = set()
        candidates: List[ProductCandidate] = []
        for i in range(count):
            anchor = anchors.nth(i)
            href = anchor.get_attribute("href")
            if not href:
                continue
            if href.startswith("//"):
                href = "https:" + href
            if "/item/" not in href:
                continue
            clean_url = href.split("?")[0]
            if clean_url in seen_urls:
                continue
            seen_urls.add(clean_url)

            # Walk up to a reasonably-sized container so we capture the
            # rating/orders text that sits alongside the title/price inside
            # the same product card, then parse it with regex.
            try:
                card_text = anchor.locator(
                    "xpath=ancestor::*[self::div or self::li][1]"
                ).inner_text(timeout=1000)
            except Exception:
                card_text = ""
            if not card_text:
                try:
                    card_text = anchor.inner_text(timeout=1000)
                except Exception:
                    card_text = ""

            title_text = anchor.get_attribute("title") or card_text.split("\n")[0]

            candidate = ProductCandidate(
                title=title_text.strip()[:200],
                url=clean_url,
                rating=parse_rating(card_text),
                review_count=parse_review_count(card_text),
                orders=parse_orders(card_text),
                price=parse_price(card_text),
            )
            candidates.append(candidate)

            if len(candidates) >= config.MAX_CANDIDATES_TO_CHECK * 2:
                # Gather a bit more than we need in case some fail the
                # supplier-rating check later.
                break

        # Prefer candidates that already show a rating and enough reviews,
        # so we spend detailed-page-visit time on the most promising ones.
        candidates.sort(
            key=lambda c: ((c.rating or 0), (c.review_count or 0)), reverse=True
        )
        return candidates

    def _enrich_from_product_page(self, candidate: ProductCandidate) -> None:
        """Visit the product page to fill in whatever the search-results
        card didn't already give us: rating, review count, orders sold,
        and price. No store/supplier page visit anymore - this only reads
        the product page itself, which is faster and less likely to hit a
        second layer of anti-bot checks."""
        page = self._page
        page.goto(candidate.url, wait_until="domcontentloaded", timeout=45000)
        self._dismiss_popups(page)
        page.wait_for_timeout(1500)

        try:
            body_text = page.locator("body").inner_text(timeout=3000)
        except Exception:
            body_text = ""

        if candidate.rating is None:
            candidate.rating = parse_rating(body_text)
        if candidate.review_count is None:
            candidate.review_count = parse_review_count(body_text)
        if candidate.orders is None:
            candidate.orders = parse_orders(body_text)
        if candidate.price is None:
            candidate.price = parse_price(body_text)

    @staticmethod
    def _dismiss_popups(page: Page) -> None:
        """Best-effort dismissal of cookie/consent/login/app-download
        popups that AliExpress frequently shows. Non-fatal if none appear.
        """
        selectors = [
            "text=Accept All",
            "text=Accept all",
            "text=AGREE",
            "button:has-text('Got it')",
            "[class*='close']",
            ".btn-close",
        ]
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=500):
                    loc.click(timeout=1000)
                    page.wait_for_timeout(300)
            except Exception:
                continue

    @staticmethod
    def polite_delay() -> None:
        low, high = config.DELAY_BETWEEN_SEARCHES_SEC
        time.sleep(random.uniform(low, high))
