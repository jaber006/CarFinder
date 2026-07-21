"""SQLite storage (WAL mode) for listings, price history, sales, and alert dedupe."""
import json
import sqlite3
import time
from pathlib import Path
from typing import Iterable, Optional

from carfinder import config
from carfinder.models import Listing

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    url TEXT,
    title TEXT,
    description TEXT DEFAULT '',
    make TEXT,
    model TEXT,
    variant_raw TEXT,
    variant_norm TEXT,
    year INTEGER,
    km INTEGER,
    price REAL,
    price_type TEXT DEFAULT 'asking',
    state TEXT,
    suburb TEXT,
    seller_type TEXT DEFAULT 'unknown',
    auction_ends_at INTEGER,
    risk_flags TEXT DEFAULT '[]',
    first_seen INTEGER NOT NULL,
    last_seen INTEGER NOT NULL,
    delisted_at INTEGER,
    raw_json TEXT DEFAULT '{}',
    UNIQUE(source, source_id)
);
CREATE INDEX IF NOT EXISTS idx_listings_bucket
    ON listings(make, model, year);
CREATE INDEX IF NOT EXISTS idx_listings_seen ON listings(last_seen);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id INTEGER NOT NULL REFERENCES listings(id),
    price REAL,
    observed_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    description TEXT NOT NULL,
    state TEXT NOT NULL,
    buy_date TEXT,
    buy_price REAL,
    sell_date TEXT NOT NULL,
    sell_price REAL,
    costs_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS alerts_sent (
    listing_id INTEGER PRIMARY KEY REFERENCES listings(id),
    sent_at INTEGER NOT NULL
);
"""


class Database:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else config.DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.conn.commit()
        self.close()

    # -- listings -----------------------------------------------------------

    def upsert_listing(self, listing: Listing, now: Optional[int] = None) -> int:
        """Insert or refresh a listing. Records price changes in price_history.

        Returns the listing row id.
        """
        now = now or int(time.time())
        cur = self.conn.execute(
            "SELECT id, price FROM listings WHERE source=? AND source_id=?",
            (listing.source, listing.source_id),
        )
        row = cur.fetchone()
        if row:
            listing_id = row["id"]
            self.conn.execute(
                """UPDATE listings SET url=?, title=?, price=?, price_type=?,
                   state=?, suburb=?, auction_ends_at=?, last_seen=?, delisted_at=NULL,
                   description=CASE WHEN ?='' THEN description ELSE ? END,
                   make=COALESCE(?, make), model=COALESCE(?, model),
                   variant_raw=COALESCE(?, variant_raw), variant_norm=COALESCE(?, variant_norm),
                   year=COALESCE(?, year), km=COALESCE(?, km),
                   risk_flags=CASE WHEN ?='[]' THEN risk_flags ELSE ? END
                   WHERE id=?""",
                (
                    listing.url, listing.title, listing.price, listing.price_type,
                    listing.state, listing.suburb, listing.auction_ends_at, now,
                    listing.description, listing.description,
                    listing.make, listing.model,
                    listing.variant_raw, listing.variant_norm,
                    listing.year, listing.km,
                    json.dumps(listing.risk_flags), json.dumps(listing.risk_flags),
                    listing_id,
                ),
            )
            if listing.price is not None and listing.price != row["price"]:
                self.conn.execute(
                    "INSERT INTO price_history (listing_id, price, observed_at) VALUES (?,?,?)",
                    (listing_id, listing.price, now),
                )
        else:
            cur = self.conn.execute(
                """INSERT INTO listings (source, source_id, url, title, description,
                   make, model, variant_raw, variant_norm, year, km, price, price_type,
                   state, suburb, seller_type, auction_ends_at, risk_flags,
                   first_seen, last_seen, raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    listing.source, listing.source_id, listing.url, listing.title,
                    listing.description, listing.make, listing.model,
                    listing.variant_raw, listing.variant_norm, listing.year,
                    listing.km, listing.price, listing.price_type, listing.state,
                    listing.suburb, listing.seller_type, listing.auction_ends_at,
                    json.dumps(listing.risk_flags), now, now,
                    json.dumps(listing.raw, default=str),
                ),
            )
            listing_id = cur.lastrowid
            if listing.price is not None:
                self.conn.execute(
                    "INSERT INTO price_history (listing_id, price, observed_at) VALUES (?,?,?)",
                    (listing_id, listing.price, now),
                )
        self.conn.commit()
        return listing_id

    def mark_delistings(self, source: str, seen_source_ids: Iterable[str],
                        now: Optional[int] = None) -> int:
        """Mark listings from `source` not in `seen_source_ids` as delisted.

        Only call after a FULL scan of a source (not a --limit'ed run), since a
        partial scan would wrongly mark unseen listings as delisted. Delisting
        timestamps feed the days-on-market liquidity signal.
        """
        now = now or int(time.time())
        seen = set(seen_source_ids)
        cur = self.conn.execute(
            "SELECT id, source_id FROM listings WHERE source=? AND delisted_at IS NULL",
            (source,),
        )
        count = 0
        for row in cur.fetchall():
            if row["source_id"] not in seen:
                self.conn.execute(
                    "UPDATE listings SET delisted_at=? WHERE id=?", (now, row["id"])
                )
                count += 1
        self.conn.commit()
        return count

    def active_listings(self, states: Optional[list] = None) -> list:
        """Active (not delisted) listings, optionally filtered to given states."""
        q = "SELECT * FROM listings WHERE delisted_at IS NULL"
        params = []
        if states:
            q += f" AND state IN ({','.join('?' * len(states))})"
            params.extend(states)
        return [dict(r) for r in self.conn.execute(q, params).fetchall()]

    def comps_for(self, make: str, model: str, year_min: int, year_max: int,
                  km_min: Optional[int], km_max: Optional[int],
                  variant_norm: Optional[str], max_age_days: int,
                  exclude_id: Optional[int] = None) -> list:
        """Comparable listings for valuation. Auction current bids are excluded —
        they are the discounted side of the market, not the retail baseline."""
        cutoff = int(time.time()) - max_age_days * 86400
        q = """SELECT * FROM listings
               WHERE make=? AND model=? AND year BETWEEN ? AND ?
               AND price IS NOT NULL AND price > 500
               AND price_type IN ('asking', 'buy_now')
               AND last_seen >= ?"""
        params = [make, model, year_min, year_max, cutoff]
        if variant_norm is not None:
            q += " AND variant_norm=?"
            params.append(variant_norm)
        if km_min is not None and km_max is not None:
            q += " AND (km IS NULL OR km BETWEEN ? AND ?)"
            params.extend([km_min, km_max])
        if exclude_id is not None:
            q += " AND id != ?"
            params.append(exclude_id)
        return [dict(r) for r in self.conn.execute(q, params).fetchall()]

    def days_on_market_samples(self, make: str, model: str, limit: int = 50) -> list:
        """Days-on-market for delisted comps: liquidity signal."""
        cur = self.conn.execute(
            """SELECT (delisted_at - first_seen) / 86400.0 AS dom FROM listings
               WHERE make=? AND model=? AND delisted_at IS NOT NULL
               ORDER BY delisted_at DESC LIMIT ?""",
            (make, model, limit),
        )
        return [r["dom"] for r in cur.fetchall()]

    # -- sales / flip tracking ---------------------------------------------

    def record_sale(self, description: str, state: str, sell_date: str,
                    sell_price: Optional[float], buy_date: Optional[str] = None,
                    buy_price: Optional[float] = None, costs: Optional[dict] = None) -> int:
        cur = self.conn.execute(
            """INSERT INTO sales (description, state, buy_date, buy_price,
               sell_date, sell_price, costs_json) VALUES (?,?,?,?,?,?,?)""",
            (description, state, buy_date, buy_price, sell_date, sell_price,
             json.dumps(costs or {})),
        )
        self.conn.commit()
        return cur.lastrowid

    def all_sales(self) -> list:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM sales ORDER BY sell_date"
            ).fetchall()
        ]

    def sales_since(self, cutoff_date: str) -> list:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM sales WHERE sell_date >= ? ORDER BY sell_date",
                (cutoff_date,),
            ).fetchall()
        ]

    # -- alert dedupe -------------------------------------------------------

    def alert_already_sent(self, listing_id: int) -> bool:
        cur = self.conn.execute(
            "SELECT 1 FROM alerts_sent WHERE listing_id=?", (listing_id,)
        )
        return cur.fetchone() is not None

    def mark_alert_sent(self, listing_id: int, now: Optional[int] = None):
        self.conn.execute(
            "INSERT OR REPLACE INTO alerts_sent (listing_id, sent_at) VALUES (?,?)",
            (listing_id, now or int(time.time())),
        )
        self.conn.commit()

    # -- stats --------------------------------------------------------------

    def stats(self) -> dict:
        one = lambda q, *p: self.conn.execute(q, p).fetchone()[0]
        return {
            "listings_total": one("SELECT COUNT(*) FROM listings"),
            "listings_active": one(
                "SELECT COUNT(*) FROM listings WHERE delisted_at IS NULL"
            ),
            "listings_with_price": one(
                "SELECT COUNT(*) FROM listings WHERE price IS NOT NULL"
            ),
            "sales_recorded": one("SELECT COUNT(*) FROM sales"),
            "sources": {
                r["source"]: r["n"]
                for r in self.conn.execute(
                    "SELECT source, COUNT(*) AS n FROM listings GROUP BY source"
                )
            },
        }
