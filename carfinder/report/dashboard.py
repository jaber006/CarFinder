"""Single-file interactive dashboard — download and open locally (file://).

Bundles everything relevant into one self-contained HTML file with no external
dependencies, so it opens by double-click in any browser and works offline:

- Overview stats + compliance banner
- Scored deals (sortable, filterable) — where the comps engine has a valuation
- Live inventory (every active listing, including cars not yet valued)
- Interactive profit calculator (NSW/Tas duty + buyer's premium baked into JS)
- Compliance / flip-tracker explainer with an interactive what-if
- Research summary (key viability findings)

Data is embedded as JSON at generation time; the calculators run client-side.
"""
import json
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from carfinder import config
from carfinder.compliance.flip_tracker import flip_status
from carfinder.db import Database
from carfinder.scoring import score_all


def _collect(db: Database, now: int) -> dict:
    scored = score_all(db, now=now)
    scored_ids = {listing["id"] for _, listing in scored}

    deals = []
    for deal, listing in scored:
        deals.append({
            "id": listing["id"],
            "tier": deal.tier,
            "score": deal.score,
            "watch": deal.watch_only,
            "title": listing["title"],
            "make": listing["make"], "model": listing["model"],
            "variant": listing["variant_norm"], "year": listing["year"],
            "km": listing["km"], "state": listing["state"],
            "suburb": listing["suburb"], "source": listing["source"],
            "price": listing["price"], "price_type": listing["price_type"],
            "url": listing["url"],
            "comps_median": deal.comps.median, "comps_n": deal.comps.n,
            "confidence": deal.comps.confidence,
            "net_delta": deal.comps.net_delta_pct,
            "gross_delta": deal.comps.delta_pct,
            "net_profit": deal.net_profit_estimate,
            "stamp_duty": deal.costs.stamp_duty,
            "premium": deal.costs.buyers_premium,
            "components": deal.components,
            "risk_flags": deal.components["risk_flags"],
            "ends": listing["auction_ends_at"],
        })

    inventory = []
    for listing in db.active_listings():
        inventory.append({
            "id": listing["id"], "title": listing["title"],
            "make": listing["make"], "model": listing["model"],
            "variant": listing["variant_norm"], "year": listing["year"],
            "km": listing["km"], "state": listing["state"],
            "suburb": listing["suburb"], "source": listing["source"],
            "price": listing["price"], "price_type": listing["price_type"],
            "url": listing["url"], "ends": listing["auction_ends_at"],
            "risk_flags": json.loads(listing["risk_flags"] or "[]"),
            "scored": listing["id"] in scored_ids,
        })

    return {
        "generated_at": now,
        "generated_str": datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M"),
        "stats": db.stats(),
        "compliance": _clean_status(flip_status(db, today=date.fromtimestamp(now))),
        "deals": deals,
        "inventory": inventory,
        "target_states": config.TARGET_STATES,
        "config": {
            "stamp_duty": config.STAMP_DUTY,
            "transfer_fees": config.TRANSFER_FEES,
            "buyers_premium": config.BUYERS_PREMIUM,
            "recon_default": config.RECON_RESERVE_DEFAULT,
            "selling_cost": config.SELLING_COST_ESTIMATE,
            "flip_rules": config.FLIP_RULES,
            "risk_deductions": config.RISK_FLAG_DEDUCTIONS,
        },
    }


def _clean_status(status: dict) -> dict:
    return {k: v for k, v in status.items() if k != "sales"}


def generate(db: Database, out_path: Optional[Path] = None,
             now: Optional[int] = None) -> Path:
    now = now or int(time.time())
    data = _collect(db, now)
    payload = json.dumps(data, default=str)

    doc = _TEMPLATE.replace("/*__DATA__*/", payload)

    if out_path is None:
        config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        out_path = config.OUTPUT_DIR / "dashboard.html"
    out_path = Path(out_path)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CarFinder dashboard</title>
<style>
  :root {
    --bg: #f1f5f9; --panel: #ffffff; --ink: #0f172a; --muted: #64748b;
    --line: #e2e8f0; --accent: #4f46e5; --accent-soft: #eef2ff;
    --shadow: 0 1px 3px rgba(15,23,42,.08), 0 1px 2px rgba(15,23,42,.04);
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#0b1120; --panel:#111827; --ink:#e5e7eb; --muted:#94a3b8;
            --line:#1f2937; --accent:#818cf8; --accent-soft:#1e1b4b;
            --shadow: 0 1px 3px rgba(0,0,0,.4); }
  }
  * { box-sizing: border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
         background:var(--bg); color:var(--ink); -webkit-font-smoothing:antialiased; }
  header { padding:20px 24px 0; }
  h1 { margin:0; font-size:22px; letter-spacing:-.02em; }
  h1 .badge { font-size:11px; font-weight:600; background:var(--accent); color:#fff;
              padding:2px 8px; border-radius:20px; vertical-align:middle; margin-left:8px; }
  .sub { color:var(--muted); font-size:13px; margin-top:4px; }
  .wrap { max-width:1200px; margin:0 auto; padding:0 24px 48px; }
  .banner { border-radius:10px; padding:12px 16px; margin:16px 0 8px; font-weight:600; font-size:14px; }
  .banner small { display:block; font-weight:400; opacity:.8; margin-top:4px; font-size:12px; }
  .b-green { background:#dcfce7; color:#166534; } .b-amber { background:#fef3c7; color:#92400e; }
  .b-red { background:#fee2e2; color:#991b1b; }
  @media (prefers-color-scheme: dark) {
    .b-green{background:#052e16;color:#86efac;} .b-amber{background:#3b2f0b;color:#fcd34d;}
    .b-red{background:#450a0a;color:#fca5a5;}
  }
  .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:12px; margin:16px 0; }
  .stat { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px; box-shadow:var(--shadow); }
  .stat .n { font-size:24px; font-weight:700; letter-spacing:-.02em; }
  .stat .l { color:var(--muted); font-size:12px; margin-top:2px; }
  nav { display:flex; gap:4px; margin:20px 0 16px; border-bottom:1px solid var(--line); flex-wrap:wrap; }
  nav button { background:none; border:none; padding:10px 14px; font-size:14px; font-weight:600;
               color:var(--muted); cursor:pointer; border-bottom:2px solid transparent; }
  nav button.active { color:var(--accent); border-bottom-color:var(--accent); }
  .tab { display:none; } .tab.active { display:block; }
  .filters { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px; align-items:center; }
  .filters select, .filters input { padding:7px 10px; border:1px solid var(--line); border-radius:8px;
              background:var(--panel); color:var(--ink); font-size:13px; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:10px; box-shadow:var(--shadow); overflow:hidden; }
  table { border-collapse:collapse; width:100%; font-size:13px; }
  th { text-align:left; background:var(--accent-soft); color:var(--ink); padding:9px 12px;
       cursor:pointer; user-select:none; white-space:nowrap; font-weight:600; position:sticky; top:0; }
  td { padding:9px 12px; border-top:1px solid var(--line); vertical-align:top; }
  td.num { text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }
  .tier { color:#fff; padding:2px 8px; border-radius:6px; font-weight:700; font-size:12px; }
  .watch { background:#64748b; color:#fff; padding:1px 6px; border-radius:5px; font-size:10px; margin-left:5px; }
  .flag { display:inline-block; background:#fef2f2; color:#b91c1c; border:1px solid #fecaca;
          padding:0 6px; border-radius:5px; font-size:11px; margin:1px 2px 1px 0; }
  @media (prefers-color-scheme: dark){ .flag{background:#450a0a;color:#fca5a5;border-color:#7f1d1d;} }
  .muted { color:var(--muted); font-size:11px; margin-top:2px; }
  a { color:var(--accent); text-decoration:none; } a:hover { text-decoration:underline; }
  .pos { color:#16a34a; font-weight:600; } .neg { color:#dc2626; font-weight:600; }
  .calc { display:grid; grid-template-columns:1fr 1fr; gap:24px; }
  @media (max-width:720px){ .calc{grid-template-columns:1fr;} }
  .calc label { display:block; font-size:13px; font-weight:600; margin:12px 0 4px; }
  .calc input, .calc select { width:100%; padding:9px 11px; border:1px solid var(--line);
              border-radius:8px; background:var(--panel); color:var(--ink); font-size:14px; }
  .break { list-style:none; padding:0; margin:0; }
  .break li { display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--line); font-size:14px; }
  .break li.total { font-weight:700; font-size:16px; border-bottom:none; border-top:2px solid var(--ink); margin-top:4px; padding-top:12px; }
  .bar { height:26px; border-radius:6px; overflow:hidden; display:flex; margin:14px 0; }
  .bar span { display:block; height:100%; }
  .research h3 { margin:20px 0 6px; font-size:15px; }
  .research p, .research li { font-size:13.5px; line-height:1.55; color:var(--ink); }
  .research .note { background:var(--accent-soft); border-radius:8px; padding:12px 14px; margin:10px 0; }
  .empty { text-align:center; color:var(--muted); padding:32px; font-size:14px; }
  .pill { font-size:11px; padding:1px 7px; border-radius:20px; background:var(--accent-soft); color:var(--accent); font-weight:600; }
  footer { color:var(--muted); font-size:12px; text-align:center; margin-top:32px; }
</style></head>
<body>
<header><div class="wrap" style="padding-bottom:0">
  <h1>CarFinder <span class="badge">local dashboard</span></h1>
  <div class="sub" id="subtitle"></div>
</div></header>
<div class="wrap">
  <div id="banner"></div>
  <div class="stats" id="stats"></div>
  <nav id="nav">
    <button data-tab="deals" class="active">Deals</button>
    <button data-tab="inventory">Live inventory</button>
    <button data-tab="calc">Profit calculator</button>
    <button data-tab="compliance">Compliance</button>
    <button data-tab="research">Should I even do this?</button>
  </nav>

  <section class="tab active" id="tab-deals">
    <div class="filters">
      <select id="f-tier"><option value="">All tiers</option></select>
      <select id="f-state"><option value="">All states</option></select>
      <select id="f-source"><option value="">All sources</option></select>
      <label style="font-size:13px;color:var(--muted)"><input type="checkbox" id="f-hidewatch"> hide WATCH</label>
    </div>
    <div class="card"><table id="deals-table"><thead></thead><tbody></tbody></table></div>
    <p class="muted" style="margin-top:10px">A deal only appears once the comps engine has a valuation for it.
      Cars with no comparables yet live under <b>Live inventory</b>. Net profit is after
      buyer's premium, stamp duty, transfer &amp; recon costs. Always run a $2 PPSR check before bidding.</p>
  </section>

  <section class="tab" id="tab-inventory">
    <div class="filters">
      <select id="i-state"><option value="">All states</option></select>
      <select id="i-source"><option value="">All sources</option></select>
      <input id="i-search" placeholder="search make / model…" style="min-width:180px">
    </div>
    <div class="card"><table id="inv-table"><thead></thead><tbody></tbody></table></div>
  </section>

  <section class="tab" id="tab-calc">
    <div class="card" style="padding:20px"><div class="calc">
      <div>
        <label>Buy price (hammer / asking) $</label>
        <input type="number" id="c-buy" value="45000">
        <label>Expected sell price $</label>
        <input type="number" id="c-sell" value="58000">
        <label>State</label>
        <select id="c-state"></select>
        <label>Source</label>
        <select id="c-source"></select>
        <label>Reconditioning / repairs $</label>
        <input type="number" id="c-recon" value="800">
      </div>
      <div>
        <div class="bar" id="c-bar"></div>
        <ul class="break" id="c-break"></ul>
        <p class="muted" id="c-note" style="margin-top:14px"></p>
      </div>
    </div></div>
  </section>

  <section class="tab" id="tab-compliance">
    <div id="compliance-body"></div>
  </section>

  <section class="tab" id="tab-research">
    <div class="card" style="padding:20px 24px" class="research"><div class="research" id="research-body"></div></div>
  </section>

  <footer>Generated by CarFinder · self-contained · works offline · not legal or financial advice</footer>
</div>

<script id="data" type="application/json">/*__DATA__*/</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const fmt = v => v==null ? '—' : '$'+Math.round(v).toLocaleString();
const pct = v => v==null ? '—' : (v*100).toFixed(1)+'%';
const TIER_C = {'A+':'#15803d','A':'#16a34a','B':'#65a30d','C':'#ca8a04','D':'#ea580c','F':'#dc2626'};
const esc = s => (s==null?'':String(s)).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function ends(ts){ if(!ts) return '—'; const h=(ts-D.generated_at)/3600; if(h<0) return 'ended';
  return h<48 ? Math.round(h)+'h' : Math.round(h/24)+'d'; }

// subtitle + stats
document.getElementById('subtitle').textContent =
  `Generated ${D.generated_str} · ${D.stats.listings_active} active listings `+
  `(${Object.entries(D.stats.sources).map(([k,v])=>`${v} ${k}`).join(', ')}) · watching ${D.target_states.join(', ')}`;
const c = D.compliance;
document.getElementById('banner').innerHTML =
  `<div class="banner b-${c.level}">${esc(c.message)}<small>${esc(c.disclaimer)}</small></div>`;
const statEls = [
  ['Scored deals', D.deals.length],
  ['Actionable (not WATCH)', D.deals.filter(d=>!d.watch).length],
  ['Live inventory', D.inventory.length],
  ['With risk flags', D.inventory.filter(i=>i.risk_flags.length).length],
  ['Sales logged (12mo)', c.count],
];
document.getElementById('stats').innerHTML = statEls.map(([l,n])=>
  `<div class="stat"><div class="n">${n}</div><div class="l">${l}</div></div>`).join('');

// tabs
document.querySelectorAll('#nav button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('#nav button').forEach(x=>x.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));
  b.classList.add('active'); document.getElementById('tab-'+b.dataset.tab).classList.add('active');
});

// ---- deals table ----
const dealCols = [
  ['tier','Tier',d=>`<span class="tier" style="background:${TIER_C[d.tier]||'#666'}">${d.tier}</span>${d.watch?'<span class="watch">WATCH</span>':''}`],
  ['score','Score',d=>d.score.toFixed(0),1],
  ['title','Vehicle',d=>`<a href="${esc(d.url)}" target="_blank">${esc(d.title)}</a><div class="muted">${esc(d.suburb||'')} ${esc(d.state||'')} · ${d.km?d.km.toLocaleString()+' km':'? km'} · ${esc(d.source)}</div>`],
  ['price','Price',d=>fmt(d.price)+`<div class="muted">${esc(d.price_type)}</div>`,1],
  ['comps_median','Comps',d=>fmt(d.comps_median)+`<div class="muted">n=${d.comps_n}, ${pct(d.confidence)} conf</div>`,1],
  ['net_profit','Est. net profit',d=>`<span class="${d.net_profit>=0?'pos':'neg'}">${fmt(d.net_profit)}</span><div class="muted">net ${pct(d.net_delta)} · duty ${fmt(d.stamp_duty)} · prem ${fmt(d.premium)}</div>`,1],
  ['risk','Risk',d=>d.risk_flags.length?d.risk_flags.map(f=>`<span class="flag">${esc(f)}</span>`).join(''):'<span class="muted">none</span>'],
  ['ends','Ends',d=>ends(d.ends),1],
];
let dealSort={key:'score',asc:false};
function fillSelect(id,vals){ const s=document.getElementById(id); [...new Set(vals)].filter(Boolean).sort().forEach(v=>{const o=document.createElement('option');o.value=v;o.textContent=v;s.appendChild(o);}); }
fillSelect('f-tier',D.deals.map(d=>d.tier)); fillSelect('f-state',D.deals.map(d=>d.state)); fillSelect('f-source',D.deals.map(d=>d.source));
function renderDeals(){
  const ft=document.getElementById('f-tier').value, fs=document.getElementById('f-state').value,
        fso=document.getElementById('f-source').value, hw=document.getElementById('f-hidewatch').checked;
  let rows=D.deals.filter(d=>(!ft||d.tier===ft)&&(!fs||d.state===fs)&&(!fso||d.source===fso)&&(!hw||!d.watch));
  rows.sort((a,b)=>{const x=a[dealSort.key],y=b[dealSort.key]; const cmp=(typeof x==='number'&&typeof y==='number')?x-y:String(x).localeCompare(String(y)); return dealSort.asc?cmp:-cmp;});
  const t=document.getElementById('deals-table');
  t.querySelector('thead').innerHTML='<tr>'+dealCols.map(c=>`<th data-k="${c[0]}" class="${c[3]?'num':''}">${c[1]}</th>`).join('')+'</tr>';
  t.querySelector('tbody').innerHTML = rows.length?rows.map(d=>'<tr>'+dealCols.map(c=>`<td class="${c[3]?'num':''}">${c[2](d)}</td>`).join('')+'</tr>').join('')
    :'<tr><td colspan="8" class="empty">No deals match — or the comps database is still cold. Keep ingesting daily and valuations sharpen.</td></tr>';
  t.querySelectorAll('th').forEach(th=>th.onclick=()=>{const k=th.dataset.k; dealSort={key:k,asc:dealSort.key===k?!dealSort.asc:false}; renderDeals();});
}
['f-tier','f-state','f-source','f-hidewatch'].forEach(id=>document.getElementById(id).onchange=renderDeals);
renderDeals();

// ---- inventory ----
const invCols=[
  ['title','Vehicle',i=>`<a href="${esc(i.url)}" target="_blank">${esc(i.title)}</a><div class="muted">${esc(i.suburb||'')} ${esc(i.state||'')} · ${esc(i.source)}${i.scored?' · <span class="pill">scored</span>':''}</div>`],
  ['year','Year',i=>i.year||'—',1],
  ['km','KM',i=>i.km?i.km.toLocaleString():'—',1],
  ['price','Price',i=>fmt(i.price)+`<div class="muted">${esc(i.price_type)}</div>`,1],
  ['risk','Risk',i=>i.risk_flags.length?i.risk_flags.map(f=>`<span class="flag">${esc(f)}</span>`).join(''):'<span class="muted">none</span>'],
  ['ends','Ends',i=>ends(i.ends),1],
];
let invSort={key:'price',asc:false};
fillSelect('i-state',D.inventory.map(i=>i.state)); fillSelect('i-source',D.inventory.map(i=>i.source));
function renderInv(){
  const fs=document.getElementById('i-state').value, fso=document.getElementById('i-source').value,
        q=document.getElementById('i-search').value.toLowerCase();
  let rows=D.inventory.filter(i=>(!fs||i.state===fs)&&(!fso||i.source===fso)&&(!q||(i.title||'').toLowerCase().includes(q)));
  rows.sort((a,b)=>{const x=a[invSort.key],y=b[invSort.key]; if(x==null)return 1; if(y==null)return -1; const cmp=(typeof x==='number')?x-y:String(x).localeCompare(String(y)); return invSort.asc?cmp:-cmp;});
  const t=document.getElementById('inv-table');
  t.querySelector('thead').innerHTML='<tr>'+invCols.map(c=>`<th data-k="${c[0]}" class="${c[3]?'num':''}">${c[1]}</th>`).join('')+'</tr>';
  t.querySelector('tbody').innerHTML=rows.length?rows.map(i=>'<tr>'+invCols.map(c=>`<td class="${c[3]?'num':''}">${c[2](i)}</td>`).join('')+'</tr>').join('')
    :'<tr><td colspan="6" class="empty">No inventory.</td></tr>';
  t.querySelectorAll('th').forEach(th=>th.onclick=()=>{const k=th.dataset.k; invSort={key:k,asc:invSort.key===k?!invSort.asc:false}; renderInv();});
}
['i-state','i-source'].forEach(id=>document.getElementById(id).onchange=renderInv);
document.getElementById('i-search').oninput=renderInv; renderInv();

// ---- profit calculator ----
const CFG=D.config;
function stampDuty(v,state){ const t=CFG.stamp_duty[state]; if(!t) return 0;
  for(const [upper,base,rate,thr] of t){ if(upper==null||v<=upper){ return base+rate*Math.ceil(Math.max(0,v-thr)/100); } } return 0; }
function premium(price,source){ const s=CFG.buyers_premium[source]; if(s==null) return 0;
  if(typeof s==='number') return price*s;
  for(const [upper,rate] of s){ if(upper==null||price<=upper) return price*rate; } return 0; }
Object.keys(CFG.stamp_duty).forEach(s=>{const o=document.createElement('option');o.value=s;o.textContent=s;document.getElementById('c-state').appendChild(o);});
Object.keys(CFG.buyers_premium).forEach(s=>{const o=document.createElement('option');o.value=s;o.textContent=s;document.getElementById('c-source').appendChild(o);});
function calc(){
  const buy=+document.getElementById('c-buy').value||0, sell=+document.getElementById('c-sell').value||0,
        state=document.getElementById('c-state').value, source=document.getElementById('c-source').value,
        recon=+document.getElementById('c-recon').value||0;
  const prem=premium(buy,source), duty=stampDuty(buy+prem,state),
        transfer=CFG.transfer_fees[state]||0, selling=CFG.selling_cost;
  const totalCost=buy+prem+duty+transfer+recon+selling, net=sell-totalCost;
  const items=[['Buy price',buy],["Buyer's premium",prem],['Stamp duty ('+state+')',duty],
    ['Transfer fee',transfer],['Reconditioning',recon],['Selling costs',selling]];
  document.getElementById('c-break').innerHTML=items.map(([l,v])=>`<li><span>${l}</span><span>${fmt(v)}</span></li>`).join('')
    +`<li><span>Total in</span><span>${fmt(totalCost)}</span></li>`
    +`<li><span>Sell price</span><span>${fmt(sell)}</span></li>`
    +`<li class="total"><span>Net profit</span><span class="${net>=0?'pos':'neg'}">${fmt(net)}</span></li>`;
  const parts=[[buy,'#94a3b8'],[prem,'#f59e0b'],[duty,'#ef4444'],[transfer,'#a78bfa'],[recon,'#06b6d4'],[selling,'#64748b'],[Math.max(0,net),'#16a34a']];
  const sum=parts.reduce((a,[v])=>a+v,0)||1;
  document.getElementById('c-bar').innerHTML=parts.map(([v,col])=>`<span style="width:${v/sum*100}%;background:${col}" title="${fmt(v)}"></span>`).join('');
  const margin=sell?net/sell:0;
  document.getElementById('c-note').innerHTML = net<0
    ? `<b class="neg">This loses money.</b> Costs (${fmt(totalCost-buy)} on top of the car) exceed the ${fmt(sell-buy)} gross spread.`
    : margin<0.06
      ? `<b class="neg">Margin ${pct(margin)} — too thin.</b> One surprise repair wipes this out. Aim for net ≥ $2,000–3,000.`
      : `<b class="pos">Net margin ${pct(margin)}.</b> Remember: profit is assessable income, and >4 sales/12mo (NSW) or 6 buys+sells (Tas) presumes unlicensed dealing.`;
}
document.querySelectorAll('#tab-calc input,#tab-calc select').forEach(el=>el.oninput=calc);
calc();

// ---- compliance ----
(function(){
  const rules=CFG.flip_rules;
  let html=`<div class="card" style="padding:20px 24px">
    <p style="font-size:14px;margin-top:0">You can sell your own cars, but do it too often and the law treats you as an
    unlicensed dealer. Both thresholds are tracked live in the banner above. Enter what you've traded to test where you'd stand:</p>`;
  html+='<div class="calc" style="margin-top:8px">';
  Object.entries(rules).forEach(([st,r])=>{
    html+=`<div><label>${st} — ${r.counts} in last 12 months</label>
      <input type="number" id="fc-${st}" value="0" min="0">
      <div class="muted" id="fo-${st}" style="margin-top:8px"></div>
      <div class="muted" style="margin-top:6px">${esc(r.law)}</div></div>`;
  });
  html+='</div></div>';
  document.getElementById('compliance-body').innerHTML=html;
  function evalC(){
    Object.entries(rules).forEach(([st,r])=>{
      const n=+document.getElementById('fc-'+st).value||0, out=document.getElementById('fo-'+st);
      let lvl='green',msg=`${n} of ${r.limit} — clear.`;
      if(n>=r.limit){lvl='red';msg=`${n} ≥ ${r.limit}: presumed unlicensed dealing. Stop or get licensed.`;}
      else if(n>=r.limit-1){lvl='amber';msg=`${n} of ${r.limit} — one more reaches the threshold.`;}
      out.innerHTML=`<span class="banner b-${lvl}" style="display:inline-block;padding:6px 12px;font-size:13px">${msg}</span>`;
    });
  }
  Object.keys(rules).forEach(st=>document.getElementById('fc-'+st).oninput=evalC); evalC();
})();

// ---- research ----
document.getElementById('research-body').innerHTML = `
  <div class="research">
  <div class="note"><b>Short answer:</b> as a casual side hustle, mostly no. Amateur auction flippers report
    ~$300–500 gross per car after fees — before duty, transfer, repairs and your time. The people who make real
    money do it at volume, which trips licensing law and tax. The occasional genuinely-underpriced car is real
    (that's what this tool hunts), but the structural economics are stacked against you.</div>
  <h3>Why the margins vanish</h3>
  <p>On a $12k buy resold at $18k, that "$6k profit" shrinks by ~$840 premium (7%), ~$385 NSW duty, ~$42 transfer,
    plus recon and selling costs. The calculator tab shows this for any numbers. <b>The margin usually IS the defect</b> —
    cheap auction cars are cheap because of write-off status, no history, or "engine turns over: no".</p>
  <h3>The legal ceiling (tracked in this dashboard)</h3>
  <p><b>NSW:</b> more than 4 sales in 12 months presumes unlicensed dealing — penalties up to $110,000 plus
    forfeiture of proceeds. <b>Tasmania:</b> 6 vehicles <i>bought or sold</i> in 12 months (purchases count, so 3
    flips reaches it). A dealer licence is a real business (~$1,893/yr in NSW) with premises and warranty obligations,
    not a cheap hack.</p>
  <h3>Tax</h3>
  <p>Flipping profit is <b>ordinary assessable income</b> — the "cars are CGT-exempt" rule doesn't shelter it. Around
    3 cars of turnover ($75k proceeds) forces GST registration.</p>
  <h3>Before every purchase</h3>
  <ul>
    <li><b>$2 PPSR check</b> per VIN — reveals finance owing, write-off (WOVR) status, stolen flags.</li>
    <li>Check the free Service NSW odometer history (fraud is surging).</li>
    <li>Auctions: no cooling-off, no warranty, usually no test drive. Statutory write-offs can't be re-registered.</li>
    <li>Used EVs are a depreciation trap right now — don't flip them.</li>
  </ul>
  <p class="muted">Full sourced write-up is in <b>carfinder/RESEARCH.md</b>. Not legal, tax or financial advice.</p>
  </div>`;
</script>
</body></html>"""
