"""Gumtree (gumtree.com.au) cars adapter — the comps engine's fuel.

Gumtree serves private-seller asking prices, which form the retail baseline
that auction prices are compared against.

IMPORTANT: gumtree.com.au sits behind edge bot protection and refused
automated requests from the development environment (HTTP 403), so this
parser is written against Gumtree's published page structure (schema.org
JSON-LD ItemList/Offer markup) and a synthetic fixture, not a live capture.
Expect to update selectors on first live run. If live runs are blocked,
DO NOT try to evade — save result pages from your own browser (File > Save
Page As) into a folder and run:

    python3 -m carfinder ingest --source gumtree --fixtures /path/to/saved/pages
"""
import html as htmllib
import json
import logging
import re
from typing import Iterator, List

from carfinder.models import Listing
from carfinder.normalize import detect_risk_flags, extract_km, parse_title
from carfinder.sources.base import SourceAdapter

logger = logging.getLogger(__name__)

JSONLD_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S
)
# Fallback: listing anchors like /s-ad/<suburb>/cars-vans-utes/<slug>/<id>
AD_LINK_RE = re.compile(
    r'href="(?P<href>/s-ad/[^"]+/(?P<id>\d{8,}))"[^>]*>(?P<text>.{0,400}?)</a>', re.S
)
PRICE_RE = re.compile(r"\$\s?([\d,]+)")

STATE_NAMES = {
    "NEW SOUTH WALES": "NSW", "VICTORIA": "VIC", "QUEENSLAND": "QLD",
    "TASMANIA": "TAS", "SOUTH AUSTRALIA": "SA", "WESTERN AUSTRALIA": "WA",
    "AUSTRALIAN CAPITAL TERRITORY": "ACT", "NORTHERN TERRITORY": "NT",
}


def _state_from_text(text: str) -> str:
    upper = text.upper()
    for name, abbr in STATE_NAMES.items():
        if name in upper:
            return abbr
    m = re.search(r"\b(NSW|VIC|QLD|TAS|SA|WA|ACT|NT)\b", upper)
    return m.group(1) if m else None


class GumtreeAdapter(SourceAdapter):
    name = "gumtree"
    base_url = "https://www.gumtree.com.au"
    # Cars category, NSW + Tas handled as separate crawls
    search_paths = [
        "/s-cars-vans-utes/nsw/c18320l3008839",
        "/s-cars-vans-utes/tasmania/c18320l3008840",
    ]

    def search_pages(self, max_pages: int) -> Iterator[str]:
        if self.fixtures_dir:
            yield from self._read_fixture("gumtree_search*.html")
            return
        pages_per_path = max(1, max_pages // len(self.search_paths))
        for path in self.search_paths:
            for page in range(1, pages_per_path + 1):
                url = f"{self.base_url}{path}"
                if page > 1:
                    url = url.replace("/c18320", f"/page-{page}/c18320")
                doc = self.fetch(url)
                if doc is None:
                    break
                yield doc

    def parse_search(self, doc: str) -> List[Listing]:
        listings = self._parse_jsonld(doc)
        if not listings:
            listings = self._parse_links(doc)
        logger.info(f"[gumtree] parsed {len(listings)} ads from search page")
        return listings

    def _parse_jsonld(self, doc: str) -> List[Listing]:
        listings = []
        for m in JSONLD_RE.finditer(doc):
            try:
                data = json.loads(m.group(1).strip())
            except json.JSONDecodeError:
                continue
            for block in data if isinstance(data, list) else [data]:
                if block.get("@type") != "ItemList":
                    continue
                for element in block.get("itemListElement", []):
                    item = element.get("item", element)
                    if item.get("@type") not in ("Product", "Car", "Vehicle"):
                        continue
                    listing = self._listing_from_jsonld(item)
                    if listing:
                        listings.append(listing)
        return listings

    def _listing_from_jsonld(self, item: dict) -> Listing:
        name = item.get("name") or ""
        url = item.get("url") or ""
        if url.startswith("/"):
            url = self.base_url + url
        m = re.search(r"/(\d{8,})/?$", url) or re.search(r"(\d{8,})", url)
        source_id = m.group(1) if m else url
        offers = item.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        price = offers.get("price")
        try:
            price = float(str(price).replace(",", "")) if price else None
        except ValueError:
            price = None
        area = offers.get("areaServed") or item.get("areaServed") or ""
        address = ""
        if isinstance(area, dict):
            address = area.get("name", "")
        elif isinstance(area, str):
            address = area
        parsed = parse_title(name)
        description = item.get("description") or ""
        km = None
        mileage = item.get("mileageFromOdometer")
        if isinstance(mileage, dict):
            try:
                km = int(float(mileage.get("value", 0))) or None
            except (ValueError, TypeError):
                km = None
        if km is None:
            km = extract_km(name + " " + description)
        year = parsed["year"]
        model_date = item.get("modelDate") or item.get("vehicleModelDate")
        if year is None and model_date:
            try:
                year = int(str(model_date)[:4])
            except ValueError:
                pass
        return Listing(
            source=self.name,
            source_id=str(source_id),
            url=url,
            title=name,
            price=price,
            price_type="asking",
            description=description[:2000],
            make=parsed["make"] or (item.get("brand") or {}).get("name", "").upper() or None,
            model=parsed["model"],
            variant_raw=parsed["variant_raw"],
            variant_norm=parsed["variant_norm"],
            year=year,
            km=km,
            state=_state_from_text(address or url),
            suburb=address or None,
            seller_type="private",
            risk_flags=detect_risk_flags(name + " " + description),
            raw={"jsonld": True},
        )

    def _parse_links(self, doc: str) -> List[Listing]:
        """Fallback when no JSON-LD: scrape ad anchors + nearby price text."""
        listings = []
        seen = set()
        for m in AD_LINK_RE.finditer(doc):
            source_id = m.group("id")
            if source_id in seen:
                continue
            seen.add(source_id)
            text = htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group("text")))
            text = re.sub(r"\s+", " ", text).strip()
            price_m = PRICE_RE.search(text)
            price = float(price_m.group(1).replace(",", "")) if price_m else None
            title = re.sub(r"\$\s?[\d,]+.*$", "", text).strip() or text
            parsed = parse_title(title)
            listings.append(Listing(
                source=self.name,
                source_id=source_id,
                url=self.base_url + m.group("href"),
                title=title,
                price=price,
                price_type="asking",
                make=parsed["make"],
                model=parsed["model"],
                variant_raw=parsed["variant_raw"],
                variant_norm=parsed["variant_norm"],
                year=parsed["year"],
                km=extract_km(text),
                state=_state_from_text(m.group("href")),
                seller_type="private",
                risk_flags=detect_risk_flags(text),
                raw={"jsonld": False},
            ))
        return listings
