"""Discord webhook alerts for high-scoring deals, with per-listing dedupe.

Pattern adapted from PharmacyFinder alerts/alert_manager.py, trimmed to the
channel actually requested (Discord) plus console output and --dry-run.
"""
import logging
import time
from datetime import date
from typing import Optional

import requests

from carfinder import config
from carfinder.compliance.flip_tracker import flip_status
from carfinder.db import Database
from carfinder.models import DealScore
from carfinder.scoring import score_all

logger = logging.getLogger(__name__)


def _format_deal(deal: DealScore, listing: dict) -> str:
    flags = ", ".join(deal.components["risk_flags"]) or "none detected"
    ends = ""
    if listing.get("auction_ends_at"):
        hours = (listing["auction_ends_at"] - time.time()) / 3600
        if hours > 0:
            ends = f"\n⏰ Auction ends in {hours:.0f}h"
    return (
        f"**[{deal.tier}] {listing['title']}** — score {deal.score:.0f}\n"
        f"💰 {listing['price_type']} ${listing['price']:,.0f} vs comps median "
        f"${deal.comps.median:,.0f} (n={deal.comps.n})\n"
        f"📈 Est. net profit after duty/fees/premium: "
        f"${deal.net_profit_estimate:,.0f} ({deal.comps.net_delta_pct:+.0%})\n"
        f"⚠️ Risk flags: {flags} — run a PPSR check ($2) before bidding"
        f"{ends}\n"
        f"🔗 {listing['url']}"
    )


def send_discord(content: str, webhook_url: Optional[str] = None) -> bool:
    url = webhook_url or config.ALERT_CONFIG["discord_webhook_url"]
    if not url:
        return False
    try:
        resp = requests.post(url, json={"content": content[:1990]}, timeout=15)
        resp.raise_for_status()
        return True
    except requests.RequestException as e:
        logger.error(f"Discord webhook failed: {e}")
        return False


def send_alerts(db: Database, dry_run: bool = False,
                threshold: Optional[float] = None,
                now: Optional[int] = None) -> dict:
    """Alert on unalerted deals scoring >= threshold. Returns a summary dict."""
    now = now or int(time.time())
    threshold = threshold if threshold is not None else \
        config.ALERT_CONFIG["score_threshold"]
    status = flip_status(db, today=date.fromtimestamp(now))

    candidates = []
    for deal, listing in score_all(db, now=now):
        if deal.score < threshold or deal.watch_only:
            continue
        if db.alert_already_sent(deal.listing_id):
            continue
        candidates.append((deal, listing))

    sent = 0
    for deal, listing in candidates:
        message = _format_deal(deal, listing)
        if status["level"] != "green":
            message += f"\n\n🚨 {status['message']}"
        if dry_run:
            print("--- DRY RUN alert ---")
            print(message)
            print()
        else:
            delivered = send_discord(message)
            if not delivered:
                print(message)  # console fallback when webhook unconfigured/failing
            db.mark_alert_sent(deal.listing_id, now=now)
            sent += 1

    summary = {
        "candidates": len(candidates),
        "sent": 0 if dry_run else sent,
        "dry_run": dry_run,
        "threshold": threshold,
        "flip_status": status["level"],
    }
    logger.info(f"Alerts: {summary}")
    return summary
