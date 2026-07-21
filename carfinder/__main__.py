"""CarFinder CLI.

    python3 -m carfinder ingest --source grays [--limit 20] [--fixtures DIR] [--enrich] [--full]
    python3 -m carfinder score
    python3 -m carfinder report
    python3 -m carfinder alert [--dry-run] [--threshold 80]
    python3 -m carfinder record-sale --description "2012 Golf R" --state NSW \\
        --sell-date 2026-08-01 --sell-price 18500 [--buy-price 12000]
    python3 -m carfinder status
"""
import argparse
import logging
import sys

from carfinder import config
from carfinder.db import Database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("carfinder")


def cmd_ingest(args):
    from carfinder.sources import SOURCES
    from carfinder.sources.base import SourceBlockedError

    if args.source not in SOURCES:
        sys.exit(f"Unknown source '{args.source}'. Available: {', '.join(SOURCES)}")
    adapter = SOURCES[args.source](fixtures_dir=args.fixtures)
    seen_ids = []
    stored = 0
    with Database() as db:
        try:
            for listing in adapter.iter_listings(limit=args.limit, enrich=args.enrich):
                db.upsert_listing(listing)
                seen_ids.append(listing.source_id)
                stored += 1
        except SourceBlockedError as e:
            logger.error(str(e))
        if args.full and seen_ids:
            delisted = db.mark_delistings(args.source, seen_ids)
            logger.info(f"Marked {delisted} listings delisted")
    logger.info(f"Ingested {stored} listings from {args.source}")


def cmd_score(args):
    from carfinder.scoring import score_all

    with Database() as db:
        deals = score_all(db)
        for deal, listing in deals[: args.top]:
            watch = " [WATCH]" if deal.watch_only else ""
            print(
                f"{deal.tier:>2} {deal.score:5.1f}{watch}  {listing['title'][:60]:<60} "
                f"${listing['price'] or 0:>9,.0f} vs ${deal.comps.median or 0:>9,.0f} "
                f"net ${deal.net_profit_estimate or 0:>8,.0f}  {listing['state'] or '?'}"
            )
        if not deals:
            print("No scoreable deals yet — ingest more listings to build comps.")


def cmd_report(args):
    from carfinder.report import csv_export, html_report

    with Database() as db:
        html_path = html_report.generate(db)
        csv_path = csv_export.generate(db)
    print(f"HTML report: {html_path}")
    print(f"CSV export:  {csv_path}")


def cmd_dashboard(args):
    from carfinder.report import dashboard

    with Database() as db:
        path = dashboard.generate(db)
    print(f"Dashboard: {path}")
    print("Open it by double-clicking, or: file://" + str(path.resolve()))


def cmd_alert(args):
    from carfinder.alerts import send_alerts

    with Database() as db:
        summary = send_alerts(db, dry_run=args.dry_run, threshold=args.threshold)
    print(summary)


def cmd_record_sale(args):
    from carfinder.compliance.flip_tracker import flip_status

    with Database() as db:
        db.record_sale(
            description=args.description,
            state=args.state,
            sell_date=args.sell_date,
            sell_price=args.sell_price,
            buy_date=args.buy_date,
            buy_price=args.buy_price,
        )
        status = flip_status(db)
    print(status["message"])
    print(status["disclaimer"])


def cmd_status(args):
    from datetime import date

    from carfinder.compliance.flip_tracker import flip_status

    problems = config.validate_config()
    with Database() as db:
        stats = db.stats()
        status = flip_status(db, today=date.today())
    print("CarFinder status")
    print(f"  DB: {config.DB_PATH}")
    for key, value in stats.items():
        print(f"  {key}: {value}")
    for state, info in status["per_state"].items():
        print(f"  flips (12mo, {state}): {info['count']}/{info['limit']} [{info['level']}]")
    if problems:
        print("  config notes:")
        for p in problems:
            print(f"    - {p}")


def main():
    parser = argparse.ArgumentParser(prog="carfinder",
                                     description="Australian car-flipping deal finder")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", help="Scrape/ingest listings from a source")
    p.add_argument("--source", required=True)
    p.add_argument("--limit", type=int, default=None,
                   help="Max listings to ingest this run")
    p.add_argument("--fixtures", default=None,
                   help="Read local HTML files from DIR instead of the network")
    p.add_argument("--enrich", action="store_true",
                   help="Also fetch detail pages (odometer, description, risk flags)")
    p.add_argument("--full", action="store_true",
                   help="Treat run as a full scan: mark unseen listings delisted")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("score", help="Score active listings and print top deals")
    p.add_argument("--top", type=int, default=25)
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("report", help="Generate HTML + CSV deal sheets")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("dashboard",
                       help="Generate the interactive single-file HTML dashboard")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("alert", help="Send Discord alerts for new high-scoring deals")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--threshold", type=float, default=None)
    p.set_defaults(func=cmd_alert)

    p = sub.add_parser("record-sale", help="Record a vehicle you sold (flip tracker)")
    p.add_argument("--description", required=True)
    p.add_argument("--state", required=True, choices=list(config.STAMP_DUTY))
    p.add_argument("--sell-date", required=True, help="YYYY-MM-DD")
    p.add_argument("--sell-price", type=float, default=None)
    p.add_argument("--buy-date", default=None)
    p.add_argument("--buy-price", type=float, default=None)
    p.set_defaults(func=cmd_record_sale)

    p = sub.add_parser("status", help="DB stats, flip count, config problems")
    p.set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
