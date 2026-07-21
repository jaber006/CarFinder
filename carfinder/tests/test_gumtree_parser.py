from carfinder.sources.gumtree import GumtreeAdapter


def test_parse_jsonld_fixture(fixtures_dir):
    adapter = GumtreeAdapter(fixtures_dir=str(fixtures_dir))
    docs = list(adapter.search_pages(max_pages=1))
    assert len(docs) == 1
    listings = adapter.parse_search(docs[0])
    assert len(listings) == 13

    golf_rs = [l for l in listings if l.model == "GOLF" and l.variant_norm == "R"]
    assert len(golf_rs) == 6
    assert all(l.price_type == "asking" for l in golf_rs)
    assert all(l.seller_type == "private" for l in golf_rs)

    tas = [l for l in listings if l.state == "TAS"]
    assert len(tas) == 3  # Hobart x2, Launceston

    m2 = next(l for l in listings if l.model == "M2")
    assert m2.make == "BMW"
    assert m2.variant_norm == "COMPETITION"
    assert m2.km == 41000
    assert m2.price == 82500


def test_fallback_link_parser():
    adapter = GumtreeAdapter(fixtures_dir=None)
    html = (
        '<div><a href="/s-ad/sydney/cars-vans-utes/2013-toyota-camry-altise/1234567890">'
        "2013 Toyota Camry Altise $9,990 145,000 km NSW</a></div>"
    )
    listings = adapter.parse_search(html)
    assert len(listings) == 1
    l = listings[0]
    assert l.source_id == "1234567890"
    assert l.make == "TOYOTA"
    assert l.model == "CAMRY"
    assert l.price == 9990
    assert l.km == 145000
