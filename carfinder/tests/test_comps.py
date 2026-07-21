import time

from carfinder.models import Listing
from carfinder.valuation.comps import value_listing


def seed_comps(db, n, price, make="VOLKSWAGEN", model="GOLF", variant="R",
               year=2012, km=120000, spread=0):
    for i in range(n):
        db.upsert_listing(Listing(
            source="gumtree", source_id=f"comp-{make}-{model}-{i}",
            url=f"http://example/{i}", title=f"{year} {make} {model} {variant}",
            price=price + (i - n // 2) * spread, price_type="asking",
            make=make, model=model, variant_norm=variant, year=year,
            km=km + i * 1000, state="NSW",
        ))


def target(db, price=12000, km=125000):
    listing_id = db.upsert_listing(Listing(
        source="grays", source_id="target-1", url="http://example/t",
        title="2012 Volkswagen Golf R", price=price, price_type="auction_current",
        make="VOLKSWAGEN", model="GOLF", variant_norm="R", year=2012,
        km=km, state="NSW",
    ))
    return next(l for l in db.active_listings() if l["id"] == listing_id)


def test_exact_bucket_median(db):
    seed_comps(db, 7, 18000)
    result = value_listing(db, target(db))
    assert result.n == 7
    assert result.median == 18000
    assert result.widen_level == 0
    assert result.confidence > 0.4
    assert abs(result.delta_pct - (18000 - 12000) / 18000) < 1e-3


def test_widening_when_variant_sparse(db):
    # Only 2 exact-variant comps, but 6 more with different variant
    seed_comps(db, 2, 18000)
    seed_comps(db, 6, 15000, variant="GTI")
    result = value_listing(db, target(db))
    assert result.widen_level >= 1  # had to drop variant
    assert result.n >= 5
    assert result.confidence < 0.75  # penalized for widening


def test_auction_prices_never_used_as_comps(db):
    for i in range(8):
        db.upsert_listing(Listing(
            source="grays", source_id=f"auc-{i}", url=f"http://example/a{i}",
            title="2012 Volkswagen Golf R", price=9000, price_type="auction_current",
            make="VOLKSWAGEN", model="GOLF", variant_norm="R", year=2012,
            km=120000, state="NSW",
        ))
    result = value_listing(db, target(db))
    assert result.n == 0
    assert result.median is None


def test_no_data_returns_zero_confidence(db):
    result = value_listing(db, target(db))
    assert result.confidence == 0.0
    assert result.median is None


def test_delisting_and_days_on_market(db):
    seed_comps(db, 3, 18000)
    now = int(time.time())
    # Re-scan sees only comp-0: others get delisted
    db.mark_delistings("gumtree", ["comp-VOLKSWAGEN-GOLF-0"], now=now)
    dom = db.days_on_market_samples("VOLKSWAGEN", "GOLF")
    assert len(dom) == 2
    active = [l["source_id"] for l in db.active_listings()]
    assert "comp-VOLKSWAGEN-GOLF-1" not in active
