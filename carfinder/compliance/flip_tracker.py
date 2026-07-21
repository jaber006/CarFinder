"""Trailing-12-month flip counter with dealer-licence warnings.

Verified thresholds (2026-07, see RESEARCH.md — not legal advice):

- NSW (Motor Dealers and Repairers Act 2013): selling MORE THAN 4 vehicles in
  12 months creates a rebuttable presumption of carrying on an unlicensed
  motor-dealing business (penalties up to $110,000 and forfeiture of sale
  proceeds). Fewer sales with clear profit-making intent can still qualify.
- Tasmania (Motor Vehicle Traders Act 2011 s.4): buying OR selling a total of
  6 or more vehicles in 12 months means you are "dealing in motor vehicles" —
  purchases count toward the threshold, so 3 buy+sell flips can reach it.

Counting is per config.FLIP_RULES: NSW counts sales; TAS counts transactions
(each recorded sale contributes its sell AND, if buy_date falls in the
window, its buy).
"""
from datetime import date, timedelta

from carfinder import config
from carfinder.db import Database

DISCLAIMER = (
    "Compliance guardrail only — not legal advice. NSW's rule is a rebuttable "
    "presumption (profit-intent sales below the threshold can still count as "
    "dealing); thresholds, fees and duty rates change. Verify with NSW Fair "
    "Trading / CBOS Tasmania and your accountant."
)


def _count_for_state(sales: list, state: str, rule: dict, cutoff: str) -> int:
    count = 0
    for sale in sales:
        if sale["state"] != state:
            continue
        if sale["sell_date"] and sale["sell_date"] >= cutoff:
            count += 1
        if rule["counts"] == "transactions" and sale["buy_date"] and \
                sale["buy_date"] >= cutoff:
            count += 1
    return count


def flip_status(db: Database, today: date = None) -> dict:
    today = today or date.today()
    cutoff = (today - timedelta(days=365)).isoformat()
    sales = db.all_sales()

    per_state = {}
    level = "green"
    messages = []
    for state, rule in config.FLIP_RULES.items():
        count = _count_for_state(sales, state, rule, cutoff)
        unit = "sales" if rule["counts"] == "sales" else "transactions (buys + sells)"
        if count >= rule["limit"]:
            state_level = "red"
            messages.append(
                f"STOP ({state}): {count} {unit} in the last 12 months — at or "
                f"over the {rule['limit']}-vehicle threshold. {rule['law']}. Do "
                "not trade another vehicle without a licence or legal advice."
            )
        elif count >= rule["limit"] - config.FLIP_WARN_MARGIN:
            state_level = "amber"
            messages.append(
                f"CAUTION ({state}): {count} {unit} in the last 12 months — "
                f"one more approaches the {rule['limit']}-vehicle threshold "
                f"under the {rule['law'].split('(')[0].strip()}."
            )
        else:
            state_level = "green"
        per_state[state] = {"count": count, "limit": rule["limit"],
                            "level": state_level}
        if state_level == "red" or (state_level == "amber" and level == "green"):
            level = state_level

    total_recent = len([s for s in sales
                        if s["sell_date"] and s["sell_date"] >= cutoff])
    if not messages:
        summary = ", ".join(
            f"{state}: {info['count']}/{info['limit']}"
            for state, info in per_state.items()
        )
        messages.append(
            f"{total_recent} vehicle sale(s) recorded in the last 12 months "
            f"({summary} against unlicensed-dealing thresholds)."
        )

    return {
        "count": total_recent,
        "per_state": per_state,
        "level": level,
        "message": " ".join(messages),
        "disclaimer": DISCLAIMER,
        "sales": [s for s in sales
                  if s["sell_date"] and s["sell_date"] >= cutoff],
    }
