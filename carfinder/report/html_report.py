"""Self-contained static HTML deal sheet — open in any browser, zero infra."""
import html
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from carfinder import config
from carfinder.compliance.flip_tracker import flip_status
from carfinder.db import Database
from carfinder.scoring import score_all

TIER_COLORS = {
    "A+": "#15803d", "A": "#16a34a", "B": "#65a30d",
    "C": "#ca8a04", "D": "#ea580c", "F": "#dc2626",
}
BANNER_COLORS = {"green": "#166534", "amber": "#92400e", "red": "#991b1b"}
BANNER_BG = {"green": "#dcfce7", "amber": "#fef3c7", "red": "#fee2e2"}


def _fmt_money(v) -> str:
    return f"${v:,.0f}" if v is not None else "—"


def _fmt_ends(ends_at, now) -> str:
    if not ends_at:
        return "—"
    hours = (ends_at - now) / 3600
    if hours < 0:
        return "ended"
    if hours < 48:
        return f"{hours:.0f}h left"
    return f"{hours / 24:.0f}d left"


def generate(db: Database, out_path: Optional[Path] = None,
             now: Optional[int] = None) -> Path:
    now = now or int(time.time())
    deals = score_all(db, now=now)
    status = flip_status(db, today=date.fromtimestamp(now))
    stats = db.stats()

    rows = []
    for deal, listing in deals:
        flags = ", ".join(deal.components["risk_flags"]) or "—"
        watch = ' <span class="watch">WATCH</span>' if deal.watch_only else ""
        rows.append(f"""
        <tr>
          <td><span class="tier" style="background:{TIER_COLORS.get(deal.tier, '#666')}">{deal.tier}</span>{watch}</td>
          <td class="num">{deal.score:.0f}</td>
          <td><a href="{html.escape(listing['url'] or '#')}" target="_blank">{html.escape(listing['title'] or '')}</a>
              <div class="sub">{html.escape(listing['suburb'] or '')} {html.escape(listing['state'] or '')}
              · {listing['km'] or '?'} km · {html.escape(listing['source'])}</div></td>
          <td class="num">{_fmt_money(listing['price'])}<div class="sub">{html.escape(listing['price_type'])}</div></td>
          <td class="num">{_fmt_money(deal.comps.median)}<div class="sub">n={deal.comps.n}, conf {deal.comps.confidence:.0%}</div></td>
          <td class="num">{_fmt_money(deal.net_profit_estimate)}<div class="sub">net {deal.comps.net_delta_pct:+.0%} · duty {_fmt_money(deal.costs.stamp_duty)} · prem {_fmt_money(deal.costs.buyers_premium)}</div></td>
          <td>{html.escape(flags)}<div class="sub">PPSR check $2 before bidding</div></td>
          <td>{_fmt_ends(listing['auction_ends_at'], now)}</td>
        </tr>""")

    body_rows = "\n".join(rows) if rows else (
        '<tr><td colspan="8" class="empty">No scoreable deals yet — the comps '
        "database needs more listings. Run ingest daily for a couple of weeks; "
        "valuations sharpen as comparables accumulate.</td></tr>"
    )

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>CarFinder deals — {datetime.fromtimestamp(now):%Y-%m-%d}</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px;
         color: #111827; background: #f9fafb; }}
  h1 {{ margin: 0 0 4px; }} .meta {{ color: #6b7280; margin-bottom: 16px; }}
  .banner {{ padding: 12px 16px; border-radius: 8px; margin: 12px 0 20px;
             font-weight: 600; }}
  .disclaimer {{ font-weight: 400; font-size: 12px; margin-top: 6px; opacity: .85; }}
  table {{ border-collapse: collapse; width: 100%; background: #fff;
           box-shadow: 0 1px 3px rgba(0,0,0,.1); border-radius: 8px; overflow: hidden; }}
  th {{ text-align: left; background: #111827; color: #f9fafb; padding: 10px 12px;
        cursor: pointer; user-select: none; white-space: nowrap; }}
  td {{ padding: 10px 12px; border-top: 1px solid #e5e7eb; vertical-align: top; }}
  td.num {{ text-align: right; white-space: nowrap; }}
  .sub {{ color: #6b7280; font-size: 12px; margin-top: 2px; }}
  .tier {{ color: #fff; padding: 2px 8px; border-radius: 6px; font-weight: 700; }}
  .watch {{ background: #6b7280; color: #fff; padding: 1px 6px; border-radius: 6px;
            font-size: 11px; margin-left: 6px; }}
  .empty {{ color: #6b7280; text-align: center; padding: 32px; }}
  a {{ color: #1d4ed8; text-decoration: none; }} a:hover {{ text-decoration: underline; }}
</style></head><body>
<h1>CarFinder deal sheet</h1>
<div class="meta">Generated {datetime.fromtimestamp(now):%Y-%m-%d %H:%M} ·
  {stats['listings_active']} active listings ({stats['listings_total']} tracked) ·
  states: {', '.join(config.TARGET_STATES)}</div>
<div class="banner" style="background:{BANNER_BG[status['level']]};color:{BANNER_COLORS[status['level']]}">
  {html.escape(status['message'])}
  <div class="disclaimer">{html.escape(status['disclaimer'])}</div>
</div>
<table id="deals">
<thead><tr>
  <th>Tier</th><th>Score</th><th>Vehicle</th><th>Price</th>
  <th>Comps median</th><th>Est. net profit</th><th>Risk flags</th><th>Auction</th>
</tr></thead>
<tbody>{body_rows}</tbody>
</table>
<script>
document.querySelectorAll('#deals th').forEach((th, idx) => {{
  th.addEventListener('click', () => {{
    const tbody = th.closest('table').querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    const asc = th.dataset.asc !== 'true';
    th.dataset.asc = asc;
    rows.sort((a, b) => {{
      const av = a.cells[idx]?.innerText.trim() || '', bv = b.cells[idx]?.innerText.trim() || '';
      const an = parseFloat(av.replace(/[$,%,]/g, '')), bn = parseFloat(bv.replace(/[$,%,]/g, ''));
      const cmp = (!isNaN(an) && !isNaN(bn)) ? an - bn : av.localeCompare(bv);
      return asc ? cmp : -cmp;
    }});
    rows.forEach(r => tbody.appendChild(r));
  }});
}});
</script>
</body></html>"""

    if out_path is None:
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out_path = config.OUTPUT_DIR / f"deals_{datetime.fromtimestamp(now):%Y-%m-%d}.html"
    out_path = Path(out_path)
    out_path.write_text(doc, encoding="utf-8")
    return out_path
