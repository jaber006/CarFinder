#!/usr/bin/env bash
# Daily CarFinder pipeline — idempotent; each step is non-fatal so one bad
# source doesn't kill the run. Schedule with cron, e.g.:
#   0 7 * * *  cd /path/to/repo && ./carfinder/daily_carfinder.sh >> carfinder/data/daily.log 2>&1
set -u
cd "$(dirname "$0")/.."   # repo root, so `python3 -m carfinder` resolves

echo "=== CarFinder daily run: $(date -u +%FT%TZ) ==="

# Full scans (enables delisting detection -> days-on-market liquidity signal)
python3 -m carfinder ingest --source grays --full --enrich || echo "WARN: grays ingest failed"
python3 -m carfinder ingest --source gumtree --full        || echo "WARN: gumtree ingest failed"

python3 -m carfinder report || echo "WARN: report failed"
python3 -m carfinder alert  || echo "WARN: alerts failed"
python3 -m carfinder status

echo "=== done: $(date -u +%FT%TZ) ==="
