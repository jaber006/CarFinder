# Source adapters — policy and status

Every adapter follows the same ground rules (enforced in `base.py`):

- **robots.txt checked** before crawling; disallowed paths are skipped.
- **≥2s between requests**, hard page cap per run, 30s timeout.
- **Public pages only.** No login walls, no CAPTCHA solving, no proxy/UA
  rotation to evade blocks. A 403/429 means the site said no — the adapter
  raises `SourceBlockedError` and stops.
- **Fixtures mode**: any adapter can run fully offline from saved HTML
  (`--fixtures DIR`). If a site blocks automated access, browse it yourself,
  save pages from your browser, and ingest those.

## Status

| Source | Status | Notes |
|---|---|---|
| **grays** | Working (verified live 2026-07-21) | Next.js `__NEXT_DATA__` JSON on search pages; legacy HTML detail pages for odometer/description. Auction stock: ex-fleet, insurance, repos — where underpriced cars actually appear. Check each sale's buyer's premium. |
| **gumtree** | Best-effort (edge-blocked from dev env) | Parser targets schema.org JSON-LD with an anchor-scrape fallback. Expect selector fixes on first live run, or use browser-saved pages via `--fixtures`. |
| pickles | Not implemented | Public search exists but is JS-heavy; candidate for a future adapter. |
| carsales | **Deliberately excluded** | Aggressive anti-bot measures and terms of use prohibit scraping. If you want carsales data, use an official/commercial API and add an adapter for it — the `SourceAdapter` interface is designed so it slots in cleanly. |
| Facebook Marketplace | **Deliberately excluded** | Login-walled; scraping would violate platform terms. |
