"""Central configuration for CarFinder.

All secrets come from environment variables (a .env file in this directory is
loaded if python-dotenv is installed). Everything else is tunable here.

Duty/fee tables are point-in-time snapshots — see RESEARCH.md for sources and
verification dates. They are estimates for deal screening, not tax advice.
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

BASE_DIR = Path(__file__).parent
DATA_DIR = Path(os.getenv("CARFINDER_DATA_DIR", BASE_DIR / "data"))
OUTPUT_DIR = Path(os.getenv("CARFINDER_OUTPUT_DIR", BASE_DIR / "output"))
DB_PATH = DATA_DIR / "carfinder.db"

# ---------------------------------------------------------------------------
# Scraping — be a polite guest. Public pages only, no login walls, no CAPTCHA
# evasion. robots.txt is checked before every crawl (sources/base.py).
# ---------------------------------------------------------------------------
SCRAPER_CONFIG = {
    "user_agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "rate_limit_delay": 2.0,  # seconds between requests, minimum
    "timeout": 30,
    "max_retries": 3,
    "max_pages_per_run": 10,  # hard cap per source per run
    "max_detail_fetches_per_run": 25,  # detail pages are fetched best-effort
}

# States of interest (listing rows outside these are still stored as comps,
# but only these states are surfaced as buyable deals)
TARGET_STATES = ["NSW", "TAS"]

# ---------------------------------------------------------------------------
# Watchlist — both segments tracked; liquidity scoring will reveal which
# actually turns over faster.
# ---------------------------------------------------------------------------
WATCHLIST = {
    "enthusiast": [
        ("BMW", "M2"),
        ("BMW", "M3"),
        ("BMW", "M4"),
        ("VOLKSWAGEN", "GOLF"),  # Golf R filtered by variant
        ("SUBARU", "WRX"),
        ("TOYOTA", "GR YARIS"),
        ("TOYOTA", "GR COROLLA"),
        ("TOYOTA", "86"),
        ("SUBARU", "BRZ"),
    ],
    "commuter": [
        ("TOYOTA", "COROLLA"),
        ("TOYOTA", "RAV4"),
        ("TOYOTA", "CAMRY"),
        ("MAZDA", "CX-5"),
        ("MAZDA", "3"),
        ("HYUNDAI", "I30"),
        ("KIA", "CERATO"),
        ("HONDA", "CR-V"),
    ],
}

# ---------------------------------------------------------------------------
# Comparables engine
# ---------------------------------------------------------------------------
COMPS_CONFIG = {
    "min_comps": 5,          # minimum comparable listings for a confident valuation
    "year_band": 1,          # +/- years in the base bucket
    "km_band": 20000,        # km bucket width
    "max_widen_level": 3,    # 0=exact, 1=drop variant, 2=year +/-2, 3=km band x2
    "widen_confidence_penalty": 0.25,  # confidence multiplier lost per widening step
    "max_comp_age_days": 120,  # ignore comps not seen within this window
}

# ---------------------------------------------------------------------------
# Scoring — weighted 0-100, tiers A+..F. Price component uses NET delta
# (after buyer's premium, stamp duty, transfer fee, recon reserve) so a car
# 15% under comps that nets 3% cannot tier as A.
# ---------------------------------------------------------------------------
SCORING_WEIGHTS = {
    "price": 40,       # net %-below-comps
    "confidence": 15,  # n comps, widening, spread
    "liquidity": 15,   # comp volume + days-on-market of delisted comps
    "urgency": 15,     # auction ending soon
    "risk": 15,        # starts full, deductions per risk flag (can go negative)
}

# Full price points at this net discount; 0 points at 0% or worse
PRICE_FULL_POINTS_AT_NET_DELTA = 0.25

RISK_FLAG_DEDUCTIONS = {
    "wovr": 15,            # on the Written-Off Vehicle Register
    "statutory": 40,       # statutory write-off: cannot be re-registered — near-fatal
    "not_running": 12,
    "no_books": 5,
    "no_key": 4,
    "flood": 20,
    "hail": 8,
    "unregistered": 3,
    "damage": 6,
    "warning_lights": 6,
    "for_parts": 30,
}

RANKING_TIERS = [
    (85, "A+"),
    (75, "A"),
    (65, "B"),
    (50, "C"),
    (35, "D"),
    (0, "F"),
]

# Deals whose valuation confidence is below this are labelled WATCH (accumulate
# more comps before trusting the number), regardless of raw score.
WATCH_CONFIDENCE_THRESHOLD = 0.45

# ---------------------------------------------------------------------------
# Transaction cost model (screening estimates — verify before bidding).
# ---------------------------------------------------------------------------
# Motor vehicle stamp duty, passenger vehicles. Structure:
#   list of (upper_bound_inclusive_or_None, base_amount, rate_per_100, threshold)
#   duty = base + rate * ceil((value - threshold) / 100)
STAMP_DUTY = {
    # Revenue NSW, verified 2026-07: $3/$100 to $44,999; passenger vehicles
    # $45,000+: $1,350 + $5/$100 over $45,000
    "NSW": [
        (44999, 0.0, 3.0, 0),
        (None, 1350.0, 5.0, 45000),
    ],
    # SRO Tasmania, verified 2026-07: <=$600 flat $20; $3/$100 to $35,000;
    # $1,050 + $11/$100 over $35,000 to $40,000; $4/$100 of total at $40,000+
    "TAS": [
        (600, 20.0, 0.0, 0),
        (35000, 0.0, 3.0, 0),
        (40000, 1050.0, 11.0, 35000),
        (None, 0.0, 4.0, 0),
    ],
}

# NSW on-time transfer fee from 1 Jul 2026 ($193 if lodged late!). Tas amount
# could not be verified against an official source — use the Transport Tas
# duty-and-transfer calculator before buying; ~$30 historically.
TRANSFER_FEES = {"NSW": 42.0, "TAS": 30.0}

# Auction buyer's premium by source. Either a flat fraction, or a sliding
# scale as [(upper_bound_inclusive_or_None, rate), ...] applied to the whole
# hammer price. Grays motor vehicles (per Grays help centre, verified
# 2026-07): 30% under $1,001, 20% to $2,500, 15% to $4,000, 7% at $4,001+.
# Per-lot admin fees vary by sale — always check the CONFIRM BID page.
BUYERS_PREMIUM = {
    "grays": [(1000, 0.30), (2500, 0.20), (4000, 0.15), (None, 0.07)],
    "pickles": [(1999, 0.35), (None, 0.0165)],  # ~$525 flat <$2k; $650+1.65% above — approximated
    "gumtree": 0.0,
}

# Reserve for reconditioning/detailing/minor repairs before resale
RECON_RESERVE_DEFAULT = 800.0
# Selling friction: advertising, your time, price haircut to move it
SELLING_COST_ESTIMATE = 300.0

# ---------------------------------------------------------------------------
# Compliance — unlicensed dealing thresholds (verified 2026-07, see RESEARCH.md).
# NSW (Motor Dealers and Repairers Act 2013): selling MORE THAN 4 vehicles in
# 12 months creates a rebuttable presumption of unlicensed dealing — and fewer
# sales with clear profit-making intent can still qualify.
# TAS (Motor Vehicle Traders Act 2011 s.4): 6+ vehicles BOUGHT OR SOLD (buys
# count too!) in 12 months means you are "dealing in motor vehicles".
# Not legal advice.
# ---------------------------------------------------------------------------
FLIP_RULES = {
    "NSW": {"limit": 4, "counts": "sales",
            "law": "NSW Motor Dealers and Repairers Act 2013 (presumption above 4 sales/12mo; penalties up to $110,000 + forfeiture of proceeds)"},
    "TAS": {"limit": 6, "counts": "transactions",  # buys + sells both count
            "law": "Tas Motor Vehicle Traders Act 2011 (6+ vehicles bought or sold in 12mo = dealing; ~$41,000 + ~$4,100/vehicle penalties)"},
}
FLIP_WARN_MARGIN = 1  # go amber this many transactions before the limit

# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------
ALERT_CONFIG = {
    "discord_webhook_url": os.getenv("DISCORD_WEBHOOK_URL", ""),
    "score_threshold": float(os.getenv("ALERT_SCORE_THRESHOLD", "80")),
}


def validate_config() -> list:
    """Return a list of human-readable configuration problems (empty = OK)."""
    problems = []
    total = sum(SCORING_WEIGHTS.values())
    if total != 100:
        problems.append(f"SCORING_WEIGHTS must sum to 100 (got {total})")
    for state in TARGET_STATES:
        if state not in STAMP_DUTY:
            problems.append(f"No stamp duty table for target state {state}")
        if state not in TRANSFER_FEES:
            problems.append(f"No transfer fee for target state {state}")
    if not ALERT_CONFIG["discord_webhook_url"]:
        problems.append(
            "DISCORD_WEBHOOK_URL not set — alerts will print to console only"
        )
    return problems
