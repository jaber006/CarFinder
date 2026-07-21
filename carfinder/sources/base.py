"""SourceAdapter base class: polite fetching, robots.txt compliance, fixtures mode.

Ground rules enforced here for every adapter:
- robots.txt is fetched and checked before any crawl; disallowed paths are skipped
- minimum delay between requests (SCRAPER_CONFIG.rate_limit_delay)
- hard page cap per run (SCRAPER_CONFIG.max_pages_per_run)
- public pages only; a 403 is treated as "the site said no" — we log and stop,
  we do not rotate agents/proxies or otherwise evade
- fixtures mode (--fixtures DIR) reads local HTML files instead of the network,
  so the whole pipeline runs offline
"""
import abc
import logging
import time
import urllib.robotparser
from pathlib import Path
from typing import Iterator, List, Optional
from urllib.parse import urlparse

import requests

from carfinder import config
from carfinder.models import Listing

logger = logging.getLogger(__name__)


class SourceBlockedError(Exception):
    """The site refused us (403/429). Do not push harder — see sources/README.md."""


class SourceAdapter(abc.ABC):
    name: str = "base"
    base_url: str = ""

    def __init__(self, fixtures_dir: Optional[str] = None):
        self.fixtures_dir = Path(fixtures_dir) if fixtures_dir else None
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": config.SCRAPER_CONFIG["user_agent"],
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-AU,en;q=0.9",
        })
        self._last_request_ts = 0.0
        self._robots: Optional[urllib.robotparser.RobotFileParser] = None
        self._pages_fetched = 0

    # -- politeness ---------------------------------------------------------

    def _robots_allowed(self, url: str) -> bool:
        if self.fixtures_dir:
            return True
        if self._robots is None:
            parsed = urlparse(self.base_url)
            robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
            rp = urllib.robotparser.RobotFileParser()
            try:
                self._throttle()
                resp = self._session.get(
                    robots_url, timeout=config.SCRAPER_CONFIG["timeout"]
                )
                rp.parse(resp.text.splitlines() if resp.ok else [])
                logger.info(f"[{self.name}] robots.txt fetched ({resp.status_code})")
            except requests.RequestException as e:
                logger.warning(f"[{self.name}] robots.txt unreachable ({e}); "
                               "treating as allow-all per RFC 9309 unreachable rule")
                rp.parse([])
            self._robots = rp
        allowed = self._robots.can_fetch(config.SCRAPER_CONFIG["user_agent"], url)
        if not allowed:
            logger.warning(f"[{self.name}] robots.txt disallows {url} — skipping")
        return allowed

    def _throttle(self):
        delay = config.SCRAPER_CONFIG["rate_limit_delay"]
        elapsed = time.time() - self._last_request_ts
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last_request_ts = time.time()

    def fetch(self, url: str, referer: Optional[str] = None) -> Optional[str]:
        """Politely fetch a URL. Returns HTML text, or None if skipped/blocked."""
        if self._pages_fetched >= config.SCRAPER_CONFIG["max_pages_per_run"] + \
                config.SCRAPER_CONFIG["max_detail_fetches_per_run"]:
            logger.warning(f"[{self.name}] page cap reached — stopping")
            return None
        if not self._robots_allowed(url):
            return None
        self._throttle()
        headers = {"Referer": referer} if referer else {}
        try:
            resp = self._session.get(
                url, timeout=config.SCRAPER_CONFIG["timeout"], headers=headers
            )
        except requests.RequestException as e:
            logger.error(f"[{self.name}] fetch failed for {url}: {e}")
            return None
        self._pages_fetched += 1
        logger.info(f"[{self.name}] GET {url} -> {resp.status_code} "
                    f"({len(resp.content)} bytes)")
        if resp.status_code in (403, 429):
            raise SourceBlockedError(
                f"{self.name} returned {resp.status_code} for {url}. The site is "
                "refusing automated access; do not retry aggressively. You can "
                "save pages from your own browser and re-run with --fixtures DIR."
            )
        if not resp.ok:
            return None
        return resp.text

    def _read_fixture(self, filename_glob: str) -> List[str]:
        assert self.fixtures_dir is not None
        docs = []
        for path in sorted(self.fixtures_dir.glob(filename_glob)):
            docs.append(path.read_text(encoding="utf-8", errors="replace"))
            logger.info(f"[{self.name}] fixture {path.name} loaded")
        return docs

    # -- adapter interface --------------------------------------------------

    @abc.abstractmethod
    def search_pages(self, max_pages: int) -> Iterator[str]:
        """Yield raw search-results documents (HTML), live or from fixtures."""

    @abc.abstractmethod
    def parse_search(self, doc: str) -> List[Listing]:
        """Parse one search-results document into Listing objects."""

    def enrich_detail(self, listing: Listing) -> Listing:
        """Best-effort: fetch the listing's detail page for km/description/risk
        flags. Default implementation is a no-op; adapters may override."""
        return listing

    def iter_listings(self, limit: Optional[int] = None,
                      enrich: bool = False) -> Iterator[Listing]:
        """Main entry: yield parsed listings up to `limit`."""
        count = 0
        max_pages = config.SCRAPER_CONFIG["max_pages_per_run"]
        for doc in self.search_pages(max_pages):
            for listing in self.parse_search(doc):
                if limit is not None and count >= limit:
                    return
                if enrich:
                    listing = self.enrich_detail(listing)
                yield listing
                count += 1
