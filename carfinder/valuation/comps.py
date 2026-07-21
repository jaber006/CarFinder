"""Comparables engine: value a listing against similar retail asking prices.

Bucket = (make, model, variant_norm, year +/- band, km band). If fewer than
min_comps match, progressively widen the bucket with a confidence penalty:

    level 0: exact bucket
    level 1: drop variant
    level 2: year +/- 2
    level 3: km band doubled

Auction current-bid prices are NEVER used as comps — they are the discounted
side of the market. Only asking/buy-now prices form the retail baseline.

Cold start: with an empty database most lookups return low confidence; the
scorer marks those deals WATCH rather than pretending precision. Expect the
first couple of weeks of daily runs to mostly be comps accumulation.
"""
import statistics
from typing import Optional

from carfinder import config
from carfinder.db import Database
from carfinder.models import CompsResult


def value_listing(db: Database, listing: dict) -> CompsResult:
    """Estimate market value for a listing row (dict from db.active_listings)."""
    cfg = config.COMPS_CONFIG
    make, model, year = listing.get("make"), listing.get("model"), listing.get("year")
    if not (make and model and year):
        return CompsResult(median=None, n=0, iqr=None, widen_level=0, confidence=0.0)

    km = listing.get("km")
    variant = listing.get("variant_norm")

    for level in range(cfg["max_widen_level"] + 1):
        year_band = cfg["year_band"] if level < 2 else 2
        km_band = cfg["km_band"] * (2 if level >= 3 else 1)
        use_variant = variant if level < 1 else None
        km_min = km_max = None
        if km is not None:
            km_min, km_max = max(0, km - km_band), km + km_band

        comps = db.comps_for(
            make=make, model=model,
            year_min=year - year_band, year_max=year + year_band,
            km_min=km_min, km_max=km_max,
            variant_norm=use_variant,
            max_age_days=cfg["max_comp_age_days"],
            exclude_id=listing.get("id"),
        )
        if len(comps) >= cfg["min_comps"]:
            return _result(comps, level, listing)

    # Return whatever the widest bucket had, at whatever (low) confidence
    return _result(comps, cfg["max_widen_level"], listing) if comps else CompsResult(
        median=None, n=0, iqr=None, widen_level=cfg["max_widen_level"], confidence=0.0
    )


def _result(comps: list, level: int, listing: dict) -> CompsResult:
    cfg = config.COMPS_CONFIG
    prices = sorted(c["price"] for c in comps)
    median = statistics.median(prices)
    iqr = None
    if len(prices) >= 4:
        q = statistics.quantiles(prices, n=4)
        iqr = q[2] - q[0]

    # Confidence: sample size (saturates at 3x min_comps), penalized per
    # widening step and for wide price spread relative to the median.
    n_factor = min(1.0, len(prices) / (cfg["min_comps"] * 3))
    widen_factor = (1 - cfg["widen_confidence_penalty"]) ** level
    spread_factor = 1.0
    if iqr is not None and median > 0:
        spread_factor = max(0.4, 1 - (iqr / median))
    confidence = round(n_factor * widen_factor * spread_factor, 3)

    delta_pct = None
    price = listing.get("price")
    if price and median:
        delta_pct = round((median - price) / median, 4)

    return CompsResult(
        median=median, n=len(prices), iqr=iqr, widen_level=level,
        confidence=confidence, delta_pct=delta_pct,
    )
