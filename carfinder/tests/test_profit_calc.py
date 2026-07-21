from carfinder.compliance.profit_calc import cost_breakdown, net_profit, stamp_duty


def test_nsw_duty_under_45k():
    # $3 per $100 (or part thereof)
    assert stamp_duty(20000, "NSW") == 600.0
    assert stamp_duty(20050, "NSW") == 603.0  # part of $100 rounds up
    assert stamp_duty(44999, "NSW") == 1350.0


def test_nsw_duty_over_45k():
    # $1,350 + $5 per $100 over $45,000
    assert stamp_duty(45000, "NSW") == 1350.0
    assert stamp_duty(50000, "NSW") == 1350.0 + 5 * 50
    assert stamp_duty(80000, "NSW") == 1350.0 + 5 * 350


def test_tas_duty_bands():
    assert stamp_duty(500, "TAS") == 20.0
    assert stamp_duty(20000, "TAS") == 600.0            # $3/$100
    assert stamp_duty(37000, "TAS") == 1050.0 + 11 * 20  # $1,050 + $11/$100 over 35k
    assert stamp_duty(50000, "TAS") == 4 * 500           # $4/$100 flat


def test_auction_costs_include_buyers_premium():
    # Grays sliding scale: 7% at $4,001+
    costs = cost_breakdown(30000, "NSW", "grays")
    assert costs.buyers_premium == 2100.0
    # Duty assessed on price + premium
    assert costs.stamp_duty == stamp_duty(32100, "NSW")
    assert costs.total_cost > 30000 + 2100


def test_grays_premium_sliding_scale():
    from carfinder.compliance.profit_calc import buyers_premium
    assert buyers_premium(800, "grays") == 240.0    # 30% under $1,001
    assert buyers_premium(2000, "grays") == 400.0   # 20% to $2,500
    assert buyers_premium(3500, "grays") == 525.0   # 15% to $4,000
    assert buyers_premium(10000, "grays") == 700.0  # 7% at $4,001+


def test_private_sale_no_premium():
    costs = cost_breakdown(30000, "NSW", "gumtree")
    assert costs.buyers_premium == 0.0


def test_net_profit_is_much_less_than_gross():
    # "Buy at 12k, sell at 18k = $6k profit" fantasy vs reality
    result = net_profit(12000, 18000, "NSW", "grays")
    gross = 18000 - 12000
    assert result["net_profit"] < gross - 1500
    assert result["net_profit"] > 0
    breakdown = result["costs"]
    assert breakdown.buyers_premium > 0
    assert breakdown.stamp_duty > 0
    assert breakdown.transfer_fee > 0
