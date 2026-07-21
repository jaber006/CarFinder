"""Net-margin calculator: what a flip ACTUALLY nets after transaction costs.

Gross margin (comps median - hammer price) is a fantasy number. Real costs on
every flip: auction buyer's premium, stamp duty on YOUR purchase, transfer
fee, reconditioning, selling friction. This module itemizes them so the
scorer can gate on net margin.

Duty tables are screening estimates snapshotted in config.py — verify against
Revenue NSW / SRO Tasmania before an actual purchase (see RESEARCH.md).
"""
import math
from typing import Optional

from carfinder import config
from carfinder.models import CostBreakdown


def stamp_duty(value: float, state: str) -> float:
    """Motor vehicle duty for a passenger vehicle purchase in `state`.

    Table rows: (upper_bound_inclusive_or_None, base, rate_per_100, threshold)
    duty = base + rate * ceil((value - threshold) / 100)
    """
    table = config.STAMP_DUTY.get(state)
    if not table:
        return 0.0
    for upper, base, rate, threshold in table:
        if upper is None or value <= upper:
            units = math.ceil(max(0.0, value - threshold) / 100)
            return round(base + rate * units, 2)
    return 0.0


def buyers_premium(buy_price: float, source: str) -> float:
    """Premium for a source: flat fraction, or sliding scale by hammer price."""
    scale = config.BUYERS_PREMIUM.get(source, 0.0)
    if isinstance(scale, (int, float)):
        return round(buy_price * scale, 2)
    for upper, rate in scale:
        if upper is None or buy_price <= upper:
            return round(buy_price * rate, 2)
    return 0.0


def cost_breakdown(buy_price: float, state: str, source: str,
                   recon: Optional[float] = None) -> CostBreakdown:
    premium = buyers_premium(buy_price, source)
    # Duty is assessed on your total purchase consideration; for auctions the
    # buyer's premium forms part of it.
    dutiable = buy_price + premium
    return CostBreakdown(
        buy_price=buy_price,
        buyers_premium=premium,
        stamp_duty=stamp_duty(dutiable, state),
        transfer_fee=config.TRANSFER_FEES.get(state, 0.0),
        recon_reserve=recon if recon is not None else config.RECON_RESERVE_DEFAULT,
        selling_costs=config.SELLING_COST_ESTIMATE,
    )


def net_profit(buy_price: float, est_sell_price: float, state: str,
               source: str, recon: Optional[float] = None) -> dict:
    """Itemized flip economics. est_sell_price is typically the comps median."""
    costs = cost_breakdown(buy_price, state, source, recon)
    profit = round(est_sell_price - costs.total_cost, 2)
    return {
        "buy_price": buy_price,
        "est_sell_price": est_sell_price,
        "costs": costs,
        "net_profit": profit,
        "net_margin_pct": round(profit / est_sell_price, 4) if est_sell_price else None,
    }
