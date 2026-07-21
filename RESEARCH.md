# Is car flipping actually a good way to make money? (NSW & Tasmania, July 2026)

Research compiled 2026-07-21 from official sources (legislation, Revenue NSW,
SRO Tasmania, ATO, PPSR, auction-house fee pages) plus market commentary.
**Not legal, tax or financial advice** — verify anything you act on.

## The short answer

**As a casual side hustle: mostly no.** Amateur flippers sourcing from
auctions report **~$300–500 gross per car** after auction fees on ordinary
stock — before duty, transfer, fuel, repairs and your time. The people who
make real money do skilled buying (damage assessment, cheap repair capacity)
at **volume** — and volume is exactly what triggers dealer-licensing law and
tax obligations. The occasional genuinely-underpriced car does exist (that's
what this tool hunts), but the structural economics are:

- **Transaction costs are brutal.** On a $12,000 auction buy resold at
  $18,000, the "gross $6,000" shrinks by roughly $840 buyer's premium (7%),
  ~$385 stamp duty, ~$42 transfer, plus recon and selling costs — CarFinder's
  profit calculator shows this per deal.
- **You are competing with licensed dealers** who have trade access, repair
  economics, GST input credits and no per-car licensing risk.
- **The margin usually IS the defect.** Cheap auction cars are cheap because
  of WOVR status, no service history, warning lights, or "engine turns over:
  no". Pricing the repair correctly is the actual skill.

Where it can work: one or two carefully-picked cars a year, bought well below
retail (auction ex-fleet/repossession stock), mechanically sound, in a
liquid segment (Corolla/Swift/Hilux-type Japanese ICE stock sells fastest —
used EVs currently carry high depreciation risk). That stays under the legal
thresholds and can net a few thousand per car when you buy right.

## Licensing: the hard legal ceiling

| | NSW | Tasmania |
|---|---|---|
| Law | Motor Dealers and Repairers Act 2013 | Motor Vehicle Traders Act 2011 |
| Threshold | Selling **more than 4** vehicles in 12 months creates a *rebuttable presumption* of unlicensed dealing | **6 or more vehicles bought OR sold** in 12 months = "dealing in motor vehicles" — **purchases count**, so 3 buy-and-sell flips reach it |
| Penalty | Up to 1,000 penalty units (**$110,000**); repeat: + up to 12 months imprisonment; courts may order **forfeiture of sale proceeds** | Individuals: up to 200 penalty units + 20 per vehicle (**~$41,000 + ~$4,100/vehicle** at 2025-26 unit value $205) |
| Nuance | Presumption is rebuttable both ways: >4 genuinely personal sales can be defended, but **fewer than 4 sales with clear profit intent can still be dealing** | Threshold counts vehicles located in Tasmania |

Sources: [NSW Act](https://legislation.nsw.gov.au/view/whole/html/inforce/current/act-2013-107) ·
[NSW licence guidance](https://www.nsw.gov.au/business-and-economy/running-a-business/industry-specific-business-requirements/working-as-a-motor-dealer/motor-dealer-licence) ·
[Tas Act](https://www.legislation.tas.gov.au/view/whole/html/inforce/current/act-2011-023) ·
[CBOS Tas](https://www.cbos.tas.gov.au/topics/licensing-and-registration/licensed-occupations/motor-vehicle-trader/working-in-the-industry)

**The "get a licence" workaround is a real business, not a hack:** a NSW
motor dealer licence costs **$1,893/yr** ($3,077 for 3 years), and brings
premises requirements, statutory warranty obligations, dealer notices, and
dealer-grade tax treatment.
([NSW Fair Trading fees](https://www.fairtrading.nsw.gov.au/help-centre/fees/motor-dealers-and-repairers-fees))

CarFinder's flip tracker (`record-sale` + the banner on every report/alert)
counts your trailing-12-month position against both states' rules — including
Tasmania's buys-count-too quirk.

## Tax: profits are ordinary income, not tax-free

- Profit made on a transaction entered into **with the intention of making a
  profit is assessable as ordinary income**. The famous "cars are CGT-exempt"
  rule (s.118-5 ITAA 1997) does **not** shelter flipping profits — it only
  switches off CGT, and flipping profits aren't taxed under CGT in the first
  place. ([ATO CGT exemptions](https://www.ato.gov.au/individuals-and-families/investments-and-assets/capital-gains-tax/list-of-cgt-assets-and-exemptions), ATO private rulings on car resales)
- If the activity is an *enterprise* and **GST turnover ≥ $75,000** — that's
  sale **proceeds**, not profit, so ~3 cars at $25k gets you there —
  **GST registration is mandatory**.
  ([ATO GST registration](https://www.ato.gov.au/businesses-and-organisations/gst-excise-and-indirect-taxes/gst/registering-for-gst))

## Transaction costs encoded in `config.py` (verified 2026-07)

- **NSW duty**: $3/$100 to $44,999; $1,350 + $5/$100 over $45,000
  ([Revenue NSW](https://www.revenue.nsw.gov.au/taxes-duties-levies-royalties/motor-vehicle-duty))
- **Tas duty**: ≤$600 flat $20; $3/$100 to $35,000; $1,050 + $11/$100 to
  $40,000; $4/$100 of total value at $40,000+
  ([SRO Tas](https://www.sro.tas.gov.au/motor-vehicle-duty/rates-of-duty))
- **NSW transfer fee**: **$42** on-time from 1 Jul 2026 — but **$193 if
  lodged late** (>14 days). The $34 figure in older articles is stale.
- **Tas transfer fee**: exact amount not verifiable from official pages
  (~$30 est.) — use the [Transport Tas calculator](https://www.transport.tas.gov.au/fees_forms/registration_fees/accordion/duty_and_transfer_fee_calculator).
- **Grays buyer's premium** (motor vehicles): sliding scale — 30% under
  $1,001, 20% to $2,500, 15% to $4,000, **7% at $4,001+**; per-lot admin fees
  vary, always check the CONFIRM BID page.
  ([Grays help centre](https://support.grays.com/hc/en-au/articles/900000810063-What-is-Buyer-s-Premium))
- **Pickles**: $525 flat under $2,000; **$650 + 1.65%** at $2,000+; +$100 EV
  admin; prestige/luxury/classic tiers higher.
  ([Pickles fees](https://www.pickles.com.au/fees/car))

## Risk checklist before ANY purchase

1. **PPSR search, $2/VIN** at [ppsr.gov.au](https://www.ppsr.gov.au) —
   reveals finance owing (encumbrance), **WOVR write-off status**, stolen
   flags. If you skip this and buy an encumbered car, the financier can
   repossess it from you.
2. **Odometer fraud is surging in NSW** — complaints doubled 2022→2023; a
   2025 crackdown fined 28 sellers in a month. Service NSW now shows the
   **last 3 odometer readings free** for NSW vehicles older than 5 years —
   use it.
3. **Auction terms**: no cooling-off, no statutory warranty, usually no test
   drive ("sold as is, untested"). The Grays description block (which
   CarFinder parses into risk flags) is your main information source —
   "Engine Turns Over: No" means budget for the worst.
4. **Interstate flood/hail stock** gets re-sold without disclosure; check
   WOVR status across states, not just your own.
5. **Statutory write-offs cannot be re-registered** (parts value only) —
   CarFinder's scorer treats the `statutory` flag as near-fatal.

## Market context (2026)

Used prices have normalised from the 2021-22 spike; margins are tighter than
the peak years and buyers are more cautious (ACCC published a second-hand
car consumer-issues report in Dec 2025). Fast-selling, price-stable stock is
reliable Japanese ICE (Corolla, Swift, Hilux). **Used EVs are currently a
depreciation trap** — new-EV price cuts keep repricing the used stock under
you; don't flip them, and if buying one to keep, buy the depreciation, don't
sell it.

## What this means for how you use CarFinder

1. Run it daily for 2–3 weeks before trusting valuations (cold start —
   deals show as WATCH until comps accumulate).
2. Only act on **net** margin (the tool already gates on it) of at least
   ~$2,000–3,000 — below that, one surprise repair erases the flip.
3. Stay under 4 sales/12mo (NSW) and 6 transactions/12mo (Tas) — the tool's
   banner tracks this, and remember NSW can still deem fewer profit-intent
   sales to be dealing.
4. Declare the profit as income at tax time.
5. $2 PPSR check on every VIN. No exceptions.
