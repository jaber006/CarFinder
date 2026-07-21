from carfinder.normalize import detect_risk_flags, extract_km, parse_title


def test_grays_style_title():
    p = parse_title("2015 Mercedes-Benz GLE-Class GLE350 d 4x4 Coupe (Diesel) (Auto)")
    assert p["year"] == 2015
    assert p["make"] == "MERCEDES-BENZ"
    assert p["model"] == "GLE-CLASS"


def test_golf_r_variant_canonical():
    p = parse_title("2012 Volkswagen Golf R Petrol (WOVR - Repairable)")
    assert (p["make"], p["model"], p["variant_norm"]) == ("VOLKSWAGEN", "GOLF", "R")
    # VW alias resolves to the same canonical make
    p2 = parse_title("2012 VW Golf R AWD")
    assert (p2["make"], p2["variant_norm"]) == ("VOLKSWAGEN", "R")


def test_bmw_m2_variants():
    assert parse_title("2019 BMW M2 Competition")["variant_norm"] == "COMPETITION"
    assert parse_title("2020 BMW M2 CS Coupe")["variant_norm"] == "CS"
    assert parse_title("2018 BMW M2 Pure Manual")["variant_norm"] == "PURE"


def test_corolla_trims():
    p = parse_title("2021 Toyota Corolla ZR Hybrid Hatch")
    assert (p["make"], p["model"], p["variant_norm"]) == ("TOYOTA", "COROLLA", "ZR")
    p2 = parse_title("2020 Toyota Corolla Ascent Sport")
    assert p2["variant_norm"] == "ASCENT SPORT"


def test_noise_stripped_from_variant():
    p = parse_title("2015 MAZDA CX-3 AKARI CX3A AUTO AWD DIESEL")
    assert p["make"] == "MAZDA"
    assert p["model"] == "CX-3"
    assert "AUTO" not in (p["variant_norm"] or "")
    assert "DIESEL" not in (p["variant_norm"] or "")


def test_extract_km_from_grays_description():
    assert extract_km("Indicated Odometer Reading: 67187") == 67187
    assert extract_km("Odometer Reading: 123,456 km") == 123456
    assert extract_km("done 89,000 kms, runs great") == 89000
    assert extract_km("no odometer info here") is None


def test_risk_flags_wovr_repairable():
    text = ("This Vehicle Is Listed On The Written Off Vehicle Register (WOVR). "
            "Engine Turns Over: No. No Service History. Multiple Warning Lights "
            "Are Illuminated. Scratches And Dents Visible. Sold Unregistered.")
    flags = detect_risk_flags(text)
    for expected in ("wovr", "not_running", "no_books", "warning_lights",
                     "damage", "unregistered"):
        assert expected in flags, f"missing {expected} in {flags}"


def test_statutory_supersedes_wovr():
    flags = detect_risk_flags("Statutory write-off, on the WOVR")
    assert "statutory" in flags and "wovr" not in flags


def test_clean_title_no_flags():
    assert detect_risk_flags("2019 BMW M2 Competition, full service history") == []
