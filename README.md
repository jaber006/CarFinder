# Sydney Legal Partners — AI Lead Generator (prototype)

A working prototype of an AI-assisted lead generation funnel for [Sydney Legal Partners](https://sydneylegalpartners.com.au): landing page → guided AI intake chat → lead scoring → booking → team dashboard.

**This is a demonstration.** It runs entirely in the browser with no backend — leads are stored in `localStorage` so the landing page and dashboard share data on the same machine. It is not connected to the firm's real website, calendar, or email.

## Run it

Any static file server works:

```
python -m http.server 8765 --directory slp-lead-generator
```

Then open `http://localhost:8765` (landing page) and `http://localhost:8765/dashboard.html` (team dashboard — use **Load sample data** to see it populated).

## What's in the box

| Path | What it is |
|---|---|
| `index.html` + `assets/render.js` | Landing page, rendered from `data/copy.js` |
| `assets/chat.js` | Guided intake chat — deterministic state machine, one flow per practice area |
| `assets/scoring.js` | Client-side lead scoring (fit / urgency / value / engagement → HOT / WARM / NURTURE / REFER) |
| `data/intake.js` | Intake config: 9 matter types, questions, urgency triggers keyed to statutory deadlines, out-of-scope screening, scoring rubric |
| `data/copy.js` | All landing page copy, disclaimers, practice-area hooks |
| `dashboard.html` + `assets/dashboard.js` | Team dashboard: stat tiles, lead table, score breakdowns, transcripts, CSV export |
| `config/system-prompt.md` | **Production** system prompt for the real Claude-API version of the chat |
| `config/scoring-prompt.md` | **Production** transcript-scoring prompt (returns structured JSON) |
| `config/guardrail-test-cases.md` | 16 adversarial test cases — run before every prompt change |

## Design decisions worth knowing

- **The chat never gives legal advice.** In this prototype that's guaranteed by construction (every message is pre-scripted). In the production LLM version it's enforced by `config/system-prompt.md` and verified with `config/guardrail-test-cases.md`.
- **Urgency is keyed to real statutory clocks** — 21-day statutory demands and bankruptcy notices, security-of-payment deadlines, the 12-month family provision window, cooling-off periods. Any urgency flag forces the lead to HOT regardless of its numeric score.
- **Out-of-scope screening** (family, criminal, immigration, personal injury, employee-side employment) stops intake immediately and refers to the Law Society of NSW — referrals are still logged so the firm can see demand patterns.
- **Conflict check first:** the other party's name is captured early and surfaced on every lead so the firm can run a conflict check before the clarity call.
- **Contact details are the gate:** no lead can be HOT or WARM without a name and a working contact method.

## Path to production

1. **Backend** — replace `localStorage` with Supabase (Postgres + row-level security, Sydney region for data residency): `leads` and `conversations` tables, API routes for the chat.
2. **Real AI chat** — swap the scripted state machine for the Claude API using `config/system-prompt.md`. Keep the scripted flow as fallback. Run all 16 guardrail tests before launch and after any prompt change.
3. **Scoring** — run `config/scoring-prompt.md` over each completed transcript server-side; keep the client heuristic as instant pre-score.
4. **Notifications** — HOT lead → immediate SMS/email to the firm (Twilio / Zapier). WARM → booking link + same-day follow-up. NURTURE → email sequence.
5. **Booking** — replace demo slots with Microsoft Bookings or Calendly.
6. **Compliance sign-off** — the firm's principal reviews all copy against NSW legal-advertising rules, the privacy collection notice, and the referral wording before anything goes live.
7. **Traffic** — point Google Ads / LSAs at per-practice-area versions of this page; the chat pre-selects the matching matter type.
