"""Grays (grays.com) auction adapter.

Search pages are a Next.js app embedding Algolia results in a
`__NEXT_DATA__` JSON blob — far more stable than scraping HTML. Detail (lot)
pages are a legacy ASP.NET app; we extract the odometer and the description
text (which carries WOVR status, condition notes, service history) with
regexes over the HTML.

Verified against live pages 2026-07-21; fixtures in tests/fixtures/ are
trimmed copies of real pages from that date.
"""
import html as htmllib
import json
import logging
import re
from typing import Iterator, List, Optional

from carfinder.models import Listing
from carfinder.normalize import detect_risk_flags, extract_km, parse_title
from carfinder.sources.base import SourceAdapter

logger = logging.getLogger(__name__)

NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


class GraysAdapter(SourceAdapter):
    name = "grays"
    base_url = "https://www.grays.com"
    search_path = "/search/automotive-trucks-and-marine/motor-vehiclesmotor-cycles"

    def search_pages(self, max_pages: int) -> Iterator[str]:
        if self.fixtures_dir:
            yield from self._read_fixture("grays_search*.html")
            return
        for page in range(1, max_pages + 1):
            url = f"{self.base_url}{self.search_path}"
            if page > 1:
                url += f"?page={page}"
            doc = self.fetch(url)
            if doc is None:
                return
            yield doc
            # Stop when past the last page
            if f'"page":{page}' in doc and f'"nbPages":{page}' in doc:
                return

    def parse_search(self, doc: str) -> List[Listing]:
        m = NEXT_DATA_RE.search(doc)
        if not m:
            logger.warning("[grays] no __NEXT_DATA__ blob found — page layout "
                           "may have changed")
            return []
        try:
            data = json.loads(m.group(1))
            results = data["props"]["pageProps"]["serverState"]["initialResults"]
            hits = []
            for index in results.values():
                for result in index.get("results", []):
                    hits.extend(result.get("hits", []))
        except (KeyError, TypeError, json.JSONDecodeError) as e:
            logger.warning(f"[grays] __NEXT_DATA__ structure changed: {e}")
            return []

        listings = []
        for hit in hits:
            if hit.get("ObjectType") != "LOT":
                continue
            title = hit.get("ObjectTitle") or ""
            parsed = parse_title(title)
            url = hit.get("ITEM_URL") or ""
            if url.startswith("/"):
                url = self.base_url + url
            price = hit.get("ObjectPrice")
            listing = Listing(
                source=self.name,
                source_id=str(hit.get("LOT_SKU") or hit.get("LOT_ID") or url),
                url=url,
                title=title,
                price=float(price) if price else None,
                price_type="auction_current",
                make=parsed["make"],
                model=parsed["model"],
                variant_raw=parsed["variant_raw"],
                variant_norm=parsed["variant_norm"],
                year=parsed["year"],
                state=hit.get("SaleState"),
                suburb=hit.get("SaleSuburb"),
                seller_type="auction",
                auction_ends_at=hit.get("LOT_DEFAULT_END_TIME"),
                risk_flags=detect_risk_flags(title),
                raw={
                    "status": hit.get("ObjectStatus"),
                    "reserve_status": hit.get("ReserveStatus"),
                    "reserve_pct": hit.get("ReservePercentage"),
                    "bids": hit.get("BidActionCount"),
                    "stamp": hit.get("ObjectStamp"),
                    "sale_type": hit.get("SALE_TYPE"),
                },
            )
            listings.append(listing)
        logger.info(f"[grays] parsed {len(listings)} lots from search page")
        return listings

    def enrich_detail(self, listing: Listing) -> Listing:
        """Fetch the lot page for odometer + full description (risk flags)."""
        doc: Optional[str] = None
        if self.fixtures_dir:
            docs = self._read_fixture("grays_detail*.html")
            # In fixtures mode match on source_id when present, else first file
            for d in docs:
                if listing.source_id in d:
                    doc = d
                    break
            if doc is None and docs:
                doc = docs[0]
        else:
            if listing.url:
                doc = self.fetch(listing.url,
                                 referer=self.base_url + self.search_path)
        if not doc:
            return listing
        text = htmllib.unescape(doc)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        km = extract_km(text)
        if km:
            listing.km = km
        # Keep the description segment around the vehicle details for the record
        i = text.find("Odometer")
        if i > 0:
            listing.description = text[max(0, i - 1500): i + 1500].strip()
        else:
            listing.description = text[:2000]
        listing.risk_flags = sorted(
            set(listing.risk_flags) | set(detect_risk_flags(listing.description))
        )
        return listing
