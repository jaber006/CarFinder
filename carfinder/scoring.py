"""DealScorer: 0-100 weighted score with tiers, gated on NET margin.

Components (weights in config.SCORING_WEIGHTS, sum 100):
- price (40): net %-below-comps AFTER buyer's premium, stamp duty, transfer
  fee, recon reserve and selling costs. Full points at
  PRICE_FULL_POINTS_AT_NET_DELTA (default 25% net discount), zero at <= 0.
- confidence (15): comps sample quality (n, widening, spread)
- liquidity (15): comp volume + days-on-market of delisted comps
- urgency (15): auction ending soon (<24h full, <72h partial)
- risk (15): starts full; per-flag deductions (config.RISK_FLAG_DEDUCTIONS)
  can push it negative — a statutory write-off tanks the whole score.

Deals with confidence below WATCH_CONFIDENCE_THRESHOLD are labelled
watch_only: the number isn't trustworthy yet, accumulate comps first.
"""
import json
import statistics
import time
from typing import Optional

from carfinder import config
from carfinder.compliance.profit_calc import cost_breakdown
from carfinder.db import Database
from carfinder.models import CompsResult, DealScore
from carfinder.valuation.comps import value_listing


def _tier(score: float) -> str:
    for threshold, tier in config.RANKING_TIERS:
        if score >= threshold:
            return tier
    return "F"


def score_listing(db: Database, listing: dict,
                  now: Optional[int] = None) -> Optional[DealScore]:
    """Score one active listing dict. Returns None if it can't be valued at all."""
    now = now or int(time.time())
    weights = config.SCORING_WEIGHTS

    comps = value_listing(db, listing)
    price = listing.get("price")
    state = listing.get("state")
    if not price or price <= 500 or comps.median is None:
        return None

    duty_state = state if state in config.STAMP_DUTY else "NSW"
    costs = cost_breakdown(price, duty_state, listing["source"])
    net_profit = comps.median - costs.total_cost
    net_delta = net_profit / comps.median if comps.median else 0.0
    comps.net_delta_pct = round(net_delta, 4)

    # price component: linear 0 -> full between 0% and the full-points delta
    price_pts = weights["price"] * max(
        0.0, min(1.0, net_delta / config.PRICE_FULL_POINTS_AT_NET_DELTA)
    )

    confidence_pts = weights["confidence"] * comps.confidence

    # liquidity: comp volume (halved cap) + speed of delisting (halved cap)
    dom = db.days_on_market_samples(listing["make"], listing["model"])
    volume_factor = min(1.0, comps.n / 15)
    if dom:
        median_dom = statistics.median(dom)
        speed_factor = max(0.0, min(1.0, (45 - median_dom) / 40))  # 5d=1.0, 45d=0
    else:
        speed_factor = 0.5  # unknown — neutral
    liquidity_pts = weights["liquidity"] * (0.5 * volume_factor + 0.5 * speed_factor)

    urgency_pts = 0.0
    ends = listing.get("auction_ends_at")
    if ends:
        hours_left = (ends - now) / 3600
        if 0 <= hours_left <= 24:
            urgency_pts = weights["urgency"] * 1.0
        elif 0 <= hours_left <= 72:
            urgency_pts = weights["urgency"] * 0.6
        elif hours_left > 72:
            urgency_pts = weights["urgency"] * 0.25

    flags = listing.get("risk_flags") or []
    if isinstance(flags, str):
        flags = json.loads(flags or "[]")
    deduction = sum(config.RISK_FLAG_DEDUCTIONS.get(f, 5) for f in flags)
    risk_pts = weights["risk"] - deduction  # can go negative on purpose

    total = max(0.0, min(100.0, price_pts + confidence_pts + liquidity_pts
                         + urgency_pts + risk_pts))
    watch_only = comps.confidence < config.WATCH_CONFIDENCE_THRESHOLD

    return DealScore(
        listing_id=listing["id"],
        score=round(total, 1),
        tier=_tier(total),
        components={
            "price": round(price_pts, 1),
            "confidence": round(confidence_pts, 1),
            "liquidity": round(liquidity_pts, 1),
            "urgency": round(urgency_pts, 1),
            "risk": round(risk_pts, 1),
            "risk_flags": flags,
        },
        comps=comps,
        costs=costs,
        net_profit_estimate=round(net_profit, 0),
        watch_only=watch_only,
    )


def score_all(db: Database, states: Optional[list] = None,
              now: Optional[int] = None) -> list:
    """Score all active listings in target states; sorted best-first."""
    states = states if states is not None else config.TARGET_STATES
    results = []
    for listing in db.active_listings(states=states):
        deal = score_listing(db, listing, now=now)
        if deal:
            results.append((deal, listing))
    results.sort(key=lambda pair: pair[0].score, reverse=True)
    return results
