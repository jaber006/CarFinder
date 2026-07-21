"""CSV deal-sheet export alongside the HTML report."""
import csv
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from carfinder import config
from carfinder.db import Database
from carfinder.scoring import score_all

COLUMNS = [
    "tier", "score", "watch_only", "title", "year", "make", "model", "variant",
    "km", "state", "suburb", "source", "price", "price_type", "comps_median",
    "comps_n", "confidence", "net_delta_pct", "est_net_profit", "stamp_duty",
    "buyers_premium", "risk_flags", "auction_ends_at", "url",
]


def generate(db: Database, out_path: Optional[Path] = None,
             now: Optional[int] = None) -> Path:
    now = now or int(time.time())
    deals = score_all(db, now=now)
    if out_path is None:
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out_path = config.OUTPUT_DIR / f"deals_{datetime.fromtimestamp(now):%Y-%m-%d}.csv"
    out_path = Path(out_path)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for deal, listing in deals:
            writer.writerow([
                deal.tier, deal.score, deal.watch_only, listing["title"],
                listing["year"], listing["make"], listing["model"],
                listing["variant_norm"], listing["km"], listing["state"],
                listing["suburb"], listing["source"], listing["price"],
                listing["price_type"], deal.comps.median, deal.comps.n,
                deal.comps.confidence, deal.comps.net_delta_pct,
                deal.net_profit_estimate, deal.costs.stamp_duty,
                deal.costs.buyers_premium,
                "|".join(deal.components["risk_flags"]),
                listing["auction_ends_at"], listing["url"],
            ])
    return out_path
