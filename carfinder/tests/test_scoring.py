import time

from carfinder.models import Listing
from carfinder.scoring import score_all, score_listing
from carfinder.tests.test_comps import seed_comps, target


def test_deep_discount_scores_high_tier(db):
    now = int(time.time())
    # 8 comps at $70k median; auction target at $45k with urgency, no risk flags
    seed_comps(db, 8, 70000, make="BMW", model="M2", variant="COMPETITION",
               year=2019, km=45000, spread=500)
    listing_id = db.upsert_listing(Listing(
        source="grays", source_id="m2-target", url="http://example/m2",
        title="2019 BMW M2 Competition", price=45000, price_type="auction_current",
        make="BMW", model="M2", variant_norm="COMPETITION", year=2019,
        km=47000, state="NSW", auction_ends_at=now + 12 * 3600,
    ))
    listing = next(l for l in db.active_listings() if l["id"] == listing_id)
    deal = score_listing(db, listing, now=now)
    assert deal is not None
    assert abs(deal.comps.median - 70000) <= 500  # even-n median falls between comps
    # Net delta must be well below gross (45k buy has ~$6k+ of costs on top)
    assert deal.comps.net_delta_pct < deal.comps.delta_pct
    assert deal.score >= 65
    assert deal.tier in ("A+", "A", "B")
    assert deal.net_profit_estimate > 15000


def test_net_margin_gate_blocks_thin_deals(db):
    now = int(time.time())
    # 15% under comps gross, but costs eat nearly all of it -> low price points
    seed_comps(db, 8, 14000, spread=100)
    listing = target(db, price=11900)  # ~15% under gross
    deal = score_listing(db, listing, now=now)
    assert deal.comps.delta_pct > 0.10
    assert deal.comps.net_delta_pct < 0.05
    assert deal.components["price"] < 10  # of 40
    assert deal.tier not in ("A+", "A")


def test_risk_flags_tank_score(db):
    now = int(time.time())
    seed_comps(db, 8, 18000, spread=200)
    listing_id = db.upsert_listing(Listing(
        source="grays", source_id="wovr-1", url="http://example/w",
        title="2012 Volkswagen Golf R (WOVR - Repairable)", price=9000,
        price_type="auction_current", make="VOLKSWAGEN", model="GOLF",
        variant_norm="R", year=2012, km=120000, state="NSW",
        risk_flags=["wovr", "not_running", "no_books"],
    ))
    flagged = next(l for l in db.active_listings() if l["id"] == listing_id)
    clean_id = db.upsert_listing(Listing(
        source="grays", source_id="clean-1", url="http://example/c",
        title="2012 Volkswagen Golf R", price=9000,
        price_type="auction_current", make="VOLKSWAGEN", model="GOLF",
        variant_norm="R", year=2012, km=120000, state="NSW",
    ))
    clean = next(l for l in db.active_listings() if l["id"] == clean_id)

    flagged_deal = score_listing(db, flagged, now=now)
    clean_deal = score_listing(db, clean, now=now)
    assert flagged_deal.score < clean_deal.score - 20


def test_low_confidence_marks_watch_only(db):
    now = int(time.time())
    seed_comps(db, 2, 18000)  # far below min_comps even after widening
    deal = score_listing(db, target(db), now=now)
    if deal is not None:  # may be unvaluable entirely, which is also acceptable
        assert deal.watch_only


def test_score_all_filters_to_target_states(db):
    now = int(time.time())
    seed_comps(db, 8, 18000, spread=100)
    db.upsert_listing(Listing(
        source="grays", source_id="wa-car", url="http://x", title="2012 Volkswagen Golf R",
        price=9000, price_type="auction_current", make="VOLKSWAGEN", model="GOLF",
        variant_norm="R", year=2012, km=120000, state="WA",
    ))
    deals = score_all(db, now=now)
    assert all(listing["state"] in ("NSW", "TAS") for _, listing in deals)
