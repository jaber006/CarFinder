# CarFinder — Australian car-flipping deal finder

Scans public car auction and classifieds listings (NSW + Tasmania focus),
builds its own comparables database, flags cars priced below market, scores
them on **net** margin — after auction buyer's premium, stamp duty, transfer
fee, reconditioning and selling costs — and pushes Discord alerts for
high-scoring deals.

**Read [RESEARCH.md](RESEARCH.md) before spending money.** It covers whether
flipping is actually profitable, the NSW/Tas licensing rules (selling more
than 4 vehicles in 12 months presumes unlicensed dealing), and tax treatment.
The tool bakes those guardrails in: a flip tracker warns as you approach the
licence threshold, and every deal shows net (not gross) margin plus a PPSR
check reminder.

## Quick start

```bash
git clone https://github.com/jaber006/CarFinder.git
cd CarFinder

# Install (editable) — gives you a `carfinder` command:
pip install -e .
cp .env.example .env        # add your Discord webhook URL

carfinder ingest --source grays --limit 20    # auction stock
carfinder ingest --source gumtree             # retail comps fuel
carfinder score                               # top deals to console
carfinder dashboard                           # interactive single-file HTML dashboard
carfinder report                              # static HTML + CSV deal sheet
carfinder alert --dry-run                     # preview alerts
carfinder status                              # DB stats + flip count
```

Prefer not to install? From the repo root, `python3 -m carfinder <command>`
works identically (deps: `pip install -r requirements.txt`).

Record a sale (feeds the compliance tracker):

```bash
carfinder record-sale --description "2012 Golf R" --state NSW \
    --sell-date 2026-08-01 --sell-price 18500 --buy-price 12000
```

Then open `carfinder/output/dashboard.html` in your browser — it's a single
self-contained file (no server) with deals, live inventory, an interactive
profit calculator and the compliance tracker.

## How it values cars

There is no free Australian valuation API (Redbook is paid), so CarFinder
builds its own baseline: the median of private/dealer **asking prices** per
(make, model, variant, year ±1, km band). Auction bids are never used as
comps — they're the discounted side of the market. If a bucket has fewer
than 5 comps it widens progressively (drop variant → year ±2 → wider km) at
a confidence penalty.

**Cold start is honest:** for the first couple of weeks of daily runs most
deals show as `WATCH` — the comps database isn't deep enough to trust yet.
Keep ingesting; valuations sharpen as comparables accumulate, and delistings
start feeding the days-on-market liquidity signal.

## Scoring (0–100 → tiers A+…F)

| Component | Weight | Signal |
|---|---|---|
| Price | 40 | **net** %-below-comps after all transaction costs |
| Confidence | 15 | comps count, bucket widening, price spread |
| Liquidity | 15 | comp volume + days-on-market of delisted comps |
| Urgency | 15 | auction ending <24h / <72h |
| Risk | 15 | deductions per flag: WOVR, statutory write-off, not running, flood, hail, no books, damage, warning lights… (can go negative) |

A car 15% under comps that nets 3% after costs will not tier as A — that's
the point.

## Scheduling

```bash
crontab -e
# 7am daily:
0 7 * * * cd /path/to/CarFinder && ./daily_carfinder.sh >> carfinder/data/daily.log 2>&1
```

## Sources

See [sources/README.md](sources/README.md) for adapter status and the
scraping policy (robots.txt respected, ≥2s between requests, public pages
only, no evasion; carsales and Facebook Marketplace deliberately excluded).
If a site blocks automated access, save pages from your own browser and run
with `--fixtures DIR`.

## Layout

```
CarFinder/                 repo root
├── pyproject.toml         installable; provides the `carfinder` command
├── requirements.txt
├── README.md · RESEARCH.md
├── daily_carfinder.sh     idempotent cron orchestrator
└── carfinder/             the package
    ├── __main__.py        CLI (ingest | score | report | dashboard | alert | record-sale | status)
    ├── config.py          weights, duty tables, watchlist, thresholds
    ├── db.py              SQLite (WAL): listings, price_history, sales, alert dedupe
    ├── normalize.py       title → make/model/variant/year; km + risk-flag extraction
    ├── sources/           pluggable adapters (grays, gumtree)
    ├── valuation/comps.py comparables engine
    ├── scoring.py         weighted scorer, net-margin gated
    ├── compliance/        flip tracker (licence guardrail) + profit calculator
    ├── report/            static deal sheet + CSV + interactive dashboard
    ├── alerts.py          Discord webhook, deduped
    └── tests/             offline suite (38 tests) + HTML fixtures
```

## Testing

```bash
python3 -m pytest carfinder/tests/ -q          # fully offline, 38 tests
# End-to-end without network:
carfinder ingest --source grays --fixtures carfinder/tests/fixtures --enrich
carfinder ingest --source gumtree --fixtures carfinder/tests/fixtures
carfinder dashboard && carfinder alert --dry-run
```
