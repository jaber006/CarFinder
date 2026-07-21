from datetime import date

from carfinder.compliance.flip_tracker import flip_status


def sell(db, n, sell_date, state="NSW", buy_date=None):
    for i in range(n):
        db.record_sale(f"car {state}-{sell_date}-{i}", state, sell_date, 10000,
                       buy_date=buy_date)


def test_green_below_warning(db):
    sell(db, 2, "2026-05-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["level"] == "green"
    assert status["count"] == 2


def test_nsw_amber_at_three(db):
    sell(db, 3, "2026-05-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["level"] == "amber"
    assert status["per_state"]["NSW"]["level"] == "amber"


def test_nsw_red_at_limit(db):
    sell(db, 4, "2026-05-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["level"] == "red"
    assert "STOP (NSW)" in status["message"]


def test_tas_threshold_is_six_and_counts_buys(db):
    # 3 flips in Tasmania: 3 sells + 3 buys = 6 transactions -> red,
    # even though only 3 vehicles were SOLD
    sell(db, 3, "2026-05-01", state="TAS", buy_date="2026-03-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["per_state"]["TAS"]["count"] == 6
    assert status["per_state"]["TAS"]["level"] == "red"
    assert "STOP (TAS)" in status["message"]


def test_tas_old_buys_dont_count(db):
    # Buys older than 12 months roll out of the Tas transaction count
    sell(db, 2, "2026-05-01", state="TAS", buy_date="2024-01-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["per_state"]["TAS"]["count"] == 2
    assert status["per_state"]["TAS"]["level"] == "green"


def test_states_tracked_independently(db):
    sell(db, 4, "2026-05-01", state="NSW")
    sell(db, 1, "2026-05-01", state="TAS")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["per_state"]["NSW"]["level"] == "red"
    assert status["per_state"]["TAS"]["level"] == "green"
    assert status["level"] == "red"


def test_old_sales_roll_off(db):
    sell(db, 4, "2024-01-01")
    sell(db, 1, "2026-07-01")
    status = flip_status(db, today=date(2026, 7, 21))
    assert status["count"] == 1
    assert status["level"] == "green"
