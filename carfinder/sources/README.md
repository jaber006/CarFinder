# Source adapters — policy, status and roadmap

Every adapter follows the same ground rules (enforced in `base.py`):

- **robots.txt checked** before crawling; disallowed paths are skipped.
- **≥2s between requests**, hard page cap per run, 30s timeout.
- **Public pages only.** No login walls, no CAPTCHA solving, no proxy/UA
  rotation to evade blocks. A 403/429 means the site said no — the adapter
  raises `SourceBlockedError` and stops.
- **Fixtures mode**: any adapter can run fully offline from saved HTML
  (`--fixtures DIR`). If a site blocks automation, browse it yourself, save
  the pages from your browser, and ingest those. This is the legitimate route
  for otherwise-blocked sites — you browse normally; the tool just parses the
  HTML you saved.

Adding a source = subclassing `SourceAdapter` (implement `search_pages` and
`parse_search`, optionally `enrich_detail`) and registering it in
`__init__.py`. That is the whole extension point.

## Status (reachability verified 2026-07-21)

| Source | Status | Notes |
|---|---|---|
| **grays** | ✅ Working (live-verified) | Next.js `__NEXT_DATA__` JSON on search pages + legacy HTML detail pages. Ex-fleet / insurance / repo stock — the richest source of underpriced cars. Check each sale's buyer's premium. |
| **gumtree** | ✅ Best-effort | schema.org JSON-LD parser + anchor fallback. Edge-blocked from automation (403) — use browser-saved pages via `--fixtures`. High-volume private asking prices = comps fuel. |
| **pickles** | 🟡 Planned | Site reachable; car search is a separate SPA/API layer that needs reversing before a stable adapter. #2 auction house — high value. |
| **shannons** | 🟡 Planned | Reachable with embedded JSON. Prestige/classic/enthusiast auctions — the best source for enthusiast flips (M2, GR, WRX, etc.). |
| **slattery** | 🟡 Planned | Reachable, server-rendered HTML to parse. General + salvage vehicle auctions. |
| **lloyds** | 🟡 Planned | Reachable, ASP.NET HTML. General + prestige/classic online auctions. |
| **ebay** | 🟢 Planned (API) | eBay **Browse API** — official, free developer key, no scraping. The clean way to add eBay Motors AU. Requires `EBAY_APP_ID` in `.env`. |
| **fowles** | 🔴 Blocked | Returns 403 to automated requests — `--fixtures` only. |
| **carsales** | ⛔ Excluded | Confirmed DataDome/PerimeterX bot-wall (live 403) **and** ToS prohibits scraping. No safe automated path. Options: an official carsales/Redbook data partnership (paid), or `--fixtures` with pages saved from your own browser. The `SourceAdapter` interface is designed so an official API slots in cleanly. |
| **carsales network** (CarsGuide, Drive, Autotrader AU) | ⛔ Excluded | Same anti-bot stack and ownership as carsales. |
| **Facebook Marketplace** | ⛔ Excluded | Login-walled; ToS prohibits scraping; no public listings API. `--fixtures` only. |
| **Manheim** | ⛔ Excluded | Dealer-login only; no public inventory. |

## Build order for the planned sources

1. **shannons** — enthusiast/classic stock, directly serves the M2/GR flip thesis.
2. **pickles** — largest auction volume after Grays.
3. **ebay** — API-based, legal, low-maintenance (needs a free key).
4. **slattery**, **lloyds** — HTML parsers, more brittle, lower priority.

Each is built the same way Grays was: fetch a real search page, confirm the
listing data source, write the parser against a trimmed fixture, add parser
tests, then a live `--limit 5` smoke test to confirm robots compliance and
request spacing.
