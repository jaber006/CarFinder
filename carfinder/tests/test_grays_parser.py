from carfinder.sources.grays import GraysAdapter


def make_adapter(fixtures_dir):
    return GraysAdapter(fixtures_dir=str(fixtures_dir))


def test_parse_search_fixture(fixtures_dir):
    adapter = make_adapter(fixtures_dir)
    docs = list(adapter.search_pages(max_pages=1))
    assert len(docs) == 1
    listings = adapter.parse_search(docs[0])
    assert len(listings) == 10

    by_title = {l.title: l for l in listings}
    golf = next(l for t, l in by_title.items() if "Golf R" in t)
    assert golf.make == "VOLKSWAGEN"
    assert golf.model == "GOLF"
    assert golf.variant_norm == "R"
    assert golf.price_type == "auction_current"
    assert golf.seller_type == "auction"
    assert golf.source == "grays"
    assert golf.auction_ends_at is not None

    corolla = next(l for t, l in by_title.items() if "Corolla" in t)
    assert corolla.make == "TOYOTA"
    assert corolla.model == "COROLLA"
    assert corolla.year == 2020
    assert corolla.state == "VIC"


def test_iter_listings_respects_limit(fixtures_dir):
    adapter = make_adapter(fixtures_dir)
    listings = list(adapter.iter_listings(limit=3))
    assert len(listings) == 3


def test_enrich_detail_from_fixture(fixtures_dir):
    adapter = make_adapter(fixtures_dir)
    listings = list(adapter.iter_listings(limit=1))
    enriched = adapter.enrich_detail(listings[0])
    # Detail fixture is the WOVR Golf R page: odometer + risk flags extracted
    assert enriched.km == 67187
    assert "wovr" in enriched.risk_flags
    assert "not_running" in enriched.risk_flags
    assert "Odometer" in enriched.description
