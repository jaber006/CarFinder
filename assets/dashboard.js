/* Lead dashboard — reads the same localStorage store the chat writes to.
   All lead-sourced text is rendered via textContent (visitor input is untrusted). */

(function () {
  "use strict";

  const STORE_KEY = "slp_leads_v1";
  const BAND_ORDER = ["HOT", "WARM", "NURTURE", "REFER"];
  const BAND_CLASS = { HOT: "badge-hot", WARM: "badge-warm", NURTURE: "badge-nurture", REFER: "badge-refer" };

  const $ = (id) => document.getElementById(id);
  const el = (tag, cls) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    return n;
  };

  const EMAIL_BOOKING = "Requested times by email"; // sentinel written by chat.js

  function loadLeads() {
    try {
      const v = JSON.parse(localStorage.getItem(STORE_KEY));
      return Array.isArray(v) ? v : [];
    } catch (e) {
      return [];
    }
  }
  function saveLeads(leads) {
    localStorage.setItem(STORE_KEY, JSON.stringify(leads));
  }

  /* ---------- Stats ---------- */

  function renderStats(leads) {
    const row = $("stat-row");
    row.innerHTML = "";
    const now = Date.now();
    const week = leads.filter((l) => now - Date.parse(l.createdAt) < 7 * 864e5);
    // An email-times request is NOT contact made — those leads still need a call.
    const hot = leads.filter((l) => l.band === "HOT" && (!l.booking || l.booking === EMAIL_BOOKING));
    const booked = leads.filter((l) => l.booking && l.booking !== EMAIL_BOOKING);
    const scored = leads.filter((l) => l.band !== "REFER");
    const avg = scored.length
      ? Math.round(scored.reduce((s, l) => s + (l.score || 0), 0) / scored.length)
      : 0;

    const tiles = [
      { label: "New leads — 7 days", value: week.length, note: leads.length + " all time" },
      { label: "Hot — awaiting contact", value: hot.length, note: "call these first", cls: hot.length ? "stat-hot" : "" },
      { label: "Clarity calls booked", value: booked.length, note: "via chat booking" },
      { label: "Average lead score", value: avg, note: "of 100, excl. referrals" },
    ];
    tiles.forEach((t) => {
      const tile = el("div", "stat-tile " + (t.cls || ""));
      const l = el("div", "stat-label");
      l.textContent = t.label;
      const v = el("div", "stat-value");
      v.textContent = String(t.value);
      const n = el("div", "stat-note");
      n.textContent = t.note;
      tile.append(l, v, n);
      row.appendChild(tile);
    });
  }

  /* ---------- Table ---------- */

  function fmtWhen(iso) {
    const d = new Date(iso);
    const days = Math.floor((Date.now() - d.getTime()) / 864e5);
    const time = d.toLocaleTimeString("en-AU", { hour: "numeric", minute: "2-digit" });
    if (days === 0) return "Today " + time;
    if (days === 1) return "Yesterday " + time;
    return d.toLocaleDateString("en-AU", { day: "numeric", month: "short" }) + " " + time;
  }

  function renderTable(leads) {
    const holder = $("table-holder");
    holder.innerHTML = "";
    $("lead-count").textContent = leads.length + (leads.length === 1 ? " lead" : " leads");

    if (!leads.length) {
      const e = el("div", "empty-state");
      e.innerHTML =
        'No leads yet. Try the chat on the <a href="index.html">landing page</a> — or click <strong>Load sample data</strong> to see the dashboard in action.';
      holder.appendChild(e);
      return;
    }

    const table = el("table", "lead-table");
    table.innerHTML =
      "<thead><tr><th>When</th><th>Lead</th><th>Matter</th><th>Band</th><th>Score</th><th>Booking</th></tr></thead>";
    const tbody = el("tbody");

    const sorted = leads.slice().sort((a, b) => {
      const bandDiff = BAND_ORDER.indexOf(a.band) - BAND_ORDER.indexOf(b.band);
      if (bandDiff !== 0) return bandDiff;
      return Date.parse(b.createdAt) - Date.parse(a.createdAt);
    });

    sorted.forEach((lead) => {
      const tr = el("tr");

      const tdWhen = el("td");
      tdWhen.textContent = fmtWhen(lead.createdAt);

      const tdName = el("td", "lead-name");
      const nm = document.createElement("div");
      nm.textContent = (lead.contact && lead.contact.name) || "(no name left)";
      const sub = document.createElement("small");
      sub.textContent = (lead.contact && (lead.contact.phone || lead.contact.email)) || "no contact details";
      tdName.append(nm, sub);

      const tdMatter = el("td");
      tdMatter.textContent = lead.matterLabel || "—";
      if (lead.urgentFlags && lead.urgentFlags.length) {
        const dot = el("span", "flag-dot");
        dot.textContent = "⚑ " + lead.urgentFlags.length;
        dot.title = lead.urgentFlags.join("; ");
        tdMatter.appendChild(dot);
      }

      const tdBand = el("td");
      const badge = el("span", "badge " + (BAND_CLASS[lead.band] || "badge-refer"));
      badge.textContent = lead.band;
      tdBand.appendChild(badge);

      const tdScore = el("td", "lead-score");
      tdScore.textContent = lead.band === "REFER" ? "—" : String(lead.score || 0);

      const tdBook = el("td");
      tdBook.textContent = lead.booking || "—";

      tr.append(tdWhen, tdName, tdMatter, tdBand, tdScore, tdBook);
      tr.tabIndex = 0;
      tr.setAttribute("aria-label", "Open lead details");
      tr.addEventListener("click", () => openDrawer(lead, tr));
      tr.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          openDrawer(lead, tr);
        }
      });
      tbody.appendChild(tr);
    });

    table.appendChild(tbody);
    holder.appendChild(table);
  }

  /* ---------- Practice-area bar chart (single hue, direct labels) ---------- */

  function renderChart(leads) {
    const holder = $("pa-chart");
    holder.innerHTML = "";
    const counts = {};
    leads.forEach((l) => {
      const key = l.matterLabel || "Unknown";
      counts[key] = (counts[key] || 0) + 1;
    });
    const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    if (!entries.length) {
      const p = el("div", "empty-state");
      p.textContent = "No data yet.";
      holder.appendChild(p);
      return;
    }
    const max = entries[0][1];
    entries.forEach(([label, count]) => {
      const row = el("div", "bar-row");
      const l = el("div", "bar-label");
      l.textContent = label;
      const track = el("div", "bar-track");
      const fill = el("div", "bar-fill");
      fill.style.width = Math.max(4, (count / max) * 100) + "%";
      track.appendChild(fill);
      const v = el("div", "bar-value");
      v.textContent = String(count);
      row.append(l, track, v);
      row.title = label + ": " + count + (count === 1 ? " lead" : " leads");
      holder.appendChild(row);
    });
  }

  function renderBands(leads) {
    const holder = $("band-list");
    holder.innerHTML = "";
    BAND_ORDER.forEach((band) => {
      const n = leads.filter((l) => l.band === band).length;
      const line = el("div", "band-line");
      const badge = el("span", "badge " + BAND_CLASS[band]);
      badge.textContent = band;
      const strong = el("strong");
      strong.textContent = String(n);
      line.append(badge, strong);
      holder.appendChild(line);
    });
  }

  /* ---------- Detail drawer ---------- */

  const drawer = $("drawer");
  const overlay = $("drawer-overlay");
  let drawerReturnFocus = null;

  function closeDrawer() {
    drawer.classList.remove("open");
    overlay.classList.remove("open");
    if (drawerReturnFocus) drawerReturnFocus.focus({ preventScroll: true });
  }
  overlay.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && drawer.classList.contains("open")) closeDrawer();
  });

  function section(title) {
    const s = el("div", "drawer-section");
    const h = el("h3");
    h.textContent = title;
    s.appendChild(h);
    return s;
  }

  function openDrawer(lead, sourceRow) {
    drawerReturnFocus = sourceRow || null;
    drawer.innerHTML = "";

    const head = el("div", "drawer-head");
    const headL = el("div");
    const h2 = el("h2");
    h2.textContent = (lead.contact && lead.contact.name) || "(no name left)";
    const sub = el("div", "drawer-sub");
    sub.textContent = lead.matterLabel + " · " + fmtWhen(lead.createdAt) + " · " + lead.source;
    headL.append(h2, sub);
    // Campaign attribution — what the firm needs to see to judge ad spend.
    const a = lead.attribution;
    if (a && (a.utm_campaign || a.utm_term || a.gclid || a.referrer)) {
      const attr = el("div", "drawer-sub");
      attr.style.cssText = "margin-top:4px;font-size:12px;color:var(--ink-faint);";
      const bits = [];
      if (a.utm_campaign) bits.push("Campaign: " + a.utm_campaign);
      if (a.utm_term) bits.push("Keyword: " + a.utm_term);
      if (a.gclid) bits.push("Google Ads click");
      if (a.device) bits.push(a.device);
      if (!bits.length && a.referrer) bits.push("Ref: " + a.referrer);
      attr.textContent = bits.join(" · ");
      headL.appendChild(attr);
    }
    const close = el("button", "drawer-close");
    close.innerHTML = "&times;";
    close.addEventListener("click", closeDrawer);
    head.append(headL, close);
    drawer.appendChild(head);

    const body = el("div", "drawer-body");

    // Status
    const sStatus = section("Status");
    const badge = el("span", "badge " + (BAND_CLASS[lead.band] || "badge-refer"));
    badge.textContent = lead.band + (lead.band === "REFER" ? "" : " · " + (lead.score || 0) + "/100");
    sStatus.appendChild(badge);
    if (lead.callbackRequested) {
      const cb = el("span", "flag-chip");
      cb.textContent = "Requested a callback";
      sStatus.appendChild(document.createTextNode(" "));
      sStatus.appendChild(cb);
    }
    body.appendChild(sStatus);

    // Urgency flags
    if (lead.urgentFlags && lead.urgentFlags.length) {
      const sFlags = section("Urgency flags");
      lead.urgentFlags.forEach((f) => {
        const chip = el("span", "flag-chip");
        chip.textContent = f;
        sFlags.appendChild(chip);
      });
      body.appendChild(sFlags);
    }

    // Contact + conflict check
    const sContact = section("Contact & conflict check");
    const dl = el("dl", "kv");
    const pairs = [
      ["Phone", lead.contact && lead.contact.phone],
      ["Email", lead.contact && lead.contact.email],
      ["Other party", lead.otherParty || "none given"],
      ["Booking", lead.booking],
    ];
    pairs.forEach(([k, v]) => {
      if (!v) return;
      const dt = el("dt");
      dt.textContent = k;
      const dd = el("dd");
      dd.textContent = v;
      dl.append(dt, dd);
    });
    sContact.appendChild(dl);
    if (lead.otherParty) {
      const noteP = el("p");
      noteP.style.cssText = "font-size:12px;color:var(--ink-faint);margin-top:8px;";
      noteP.textContent = "Run a conflict check on the other party before confirming the clarity call.";
      sContact.appendChild(noteP);
    }
    body.appendChild(sContact);

    // Score breakdown
    if (lead.breakdown && lead.band !== "REFER") {
      const sScore = section("Score breakdown");
      const dims = [
        ["Matter fit", lead.breakdown.fit, 30],
        ["Urgency", lead.breakdown.urgency, 30],
        ["Value", lead.breakdown.value, 25],
        ["Engagement", lead.breakdown.engagement, 15],
      ];
      dims.forEach(([label, val, maxV]) => {
        const row = el("div", "meter-row");
        const l = el("div", "m-label");
        l.textContent = label;
        const track = el("div", "meter-track");
        const fill = el("div", "meter-fill");
        fill.style.width = Math.round(((val || 0) / maxV) * 100) + "%";
        track.appendChild(fill);
        const v = el("div", "m-val");
        v.textContent = (val || 0) + "/" + maxV;
        row.append(l, track, v);
        sScore.appendChild(row);
      });
      body.appendChild(sScore);
    }

    // Answers
    if (lead.answers && lead.answers.length) {
      const sAns = section("Intake answers");
      lead.answers.forEach((a) => {
        const item = el("div", "qa-item");
        const q = el("div", "q");
        q.textContent = a.q;
        const ans = el("div", "a");
        ans.textContent = a.a;
        item.append(q, ans);
        sAns.appendChild(item);
      });
      body.appendChild(sAns);
    }

    // Transcript
    if (lead.transcript && lead.transcript.length) {
      const sT = section("Full transcript");
      const t = el("div", "transcript");
      lead.transcript.forEach((line) => {
        const div = el("div", "t-line" + (line.role === "user" ? " t-user" : ""));
        const role = el("span", "t-role");
        role.textContent = line.role === "user" ? "Visitor: " : "Assistant: ";
        div.appendChild(role);
        div.appendChild(document.createTextNode(line.text));
        t.appendChild(div);
      });
      sT.appendChild(t);
      body.appendChild(sT);
    }

    drawer.appendChild(body);
    drawer.classList.add("open");
    overlay.classList.add("open");
    close.focus({ preventScroll: true });
  }

  /* ---------- Actions ---------- */

  $("btn-clear").addEventListener("click", () => {
    if (confirm("Remove all leads from this demo?")) {
      localStorage.removeItem(STORE_KEY);
      refresh();
    }
  });

  $("btn-export").addEventListener("click", () => {
    const leads = loadLeads();
    const cols = ["createdAt", "name", "email", "phone", "matter", "band", "score", "urgentFlags", "otherParty", "booking", "source", "campaign", "keyword"];
    const esc = (v) => {
      let s = String(v == null ? "" : v);
      if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; // visitor-typed text must never execute as an Excel formula
      return '"' + s.replace(/"/g, '""') + '"';
    };
    const rows = leads.map((l) =>
      [
        l.createdAt,
        l.contact && l.contact.name,
        l.contact && l.contact.email,
        l.contact && l.contact.phone,
        l.matterLabel,
        l.band,
        l.score,
        (l.urgentFlags || []).join("; "),
        l.otherParty,
        l.booking,
        l.source,
        l.attribution && l.attribution.utm_campaign,
        l.attribution && l.attribution.utm_term,
      ].map(esc).join(",")
    );
    const csv = cols.join(",") + "\n" + rows.join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "slp-leads.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  });

  $("btn-sample").addEventListener("click", () => {
    const leads = loadLeads();
    saveLeads(sampleLeads().concat(leads));
    refresh();
  });

  /* ---------- Sample data ---------- */

  function sampleLeads() {
    const ago = (days, h) => new Date(Date.now() - days * 864e5 - (h || 0) * 36e5).toISOString();
    const mk = (o) => Object.assign({
      id: "S" + Math.random().toString(36).slice(2, 8).toUpperCase(),
      source: "Landing page chat",
      urgentFlags: [],
      answers: [],
      transcript: [],
      booking: null,
      otherParty: null,
      callbackRequested: false,
      outOfScope: false,
      needsReview: false,
    }, o);

    return [
      mk({
        createdAt: ago(0, 2), matterLabel: "Bankruptcy and Insolvency", matterId: "bankruptcy-insolvency",
        source: "Google Ads",
        attribution: { utm_source: "google", utm_campaign: "insolvency-nsw", utm_term: "statutory demand lawyer", gclid: "demo", device: "mobile" },
        contact: { name: "Marco Ferraro", phone: "0412 336 108", email: "marco@ferrarotransport.com.au" },
        otherParty: "Apex Fuel Distributors Pty Ltd",
        urgentFlags: ["Statutory demand / bankruptcy notice — 21-day clock", "Formal document received recently — statutory clock running"],
        score: 91, band: "HOT",
        breakdown: { fit: 30, urgency: 30, value: 19, engagement: 12, urgentFlags: [] },
        answers: [
          { q: "Which of these sounds most like your situation?", a: "I've received a formal document like a statutory demand or bankruptcy notice" },
          { q: "Is this about you personally, or about a company?", a: "My company" },
          { q: "Have any formal documents landed?", a: "A statutory demand" },
          { q: "When did it turn up?", a: "Within the last week" },
        ],
        booking: "Tomorrow 9:30 am",
      }),
      mk({
        createdAt: ago(0, 5), matterLabel: "Building and Construction Law", matterId: "building-construction",
        contact: { name: "Priya Sharma", phone: "0433 902 551", email: "priya.sharma@gmail.com" },
        otherParty: "Harbourline Constructions",
        urgentFlags: ["Work stopped mid-project"],
        score: 78, band: "HOT",
        breakdown: { fit: 30, urgency: 24, value: 16, engagement: 13, urgentFlags: [] },
        answers: [
          { q: "Which best describes you?", a: "A homeowner with a building problem" },
          { q: "What's the main issue?", a: "Delays, or a builder walking off the job" },
          { q: "Roughly how much money is involved?", a: "$100,000 – $500,000" },
        ],
      }),
      mk({
        createdAt: ago(1, 3), matterLabel: "Debt Recovery", matterId: "debt-recovery",
        source: "Google Ads",
        attribution: { utm_source: "google", utm_campaign: "debt-recovery-syd", utm_term: "recover unpaid invoices", gclid: "demo", device: "desktop" },
        contact: { name: "Tony Nguyen", phone: "0401 887 224", email: "tony@nguyenelectrical.com.au" },
        otherParty: "Westfield Fitouts Pty Ltd",
        score: 64, band: "WARM",
        breakdown: { fit: 30, urgency: 8, value: 16, engagement: 12, urgentFlags: [] },
        answers: [
          { q: "Which side of the debt are you on?", a: "Someone owes me (or my business) money" },
          { q: "Roughly how much?", a: "$20,000 – $100,000" },
          { q: "How long outstanding?", a: "3 – 12 months" },
          { q: "What's been tried?", a: "A formal letter of demand" },
        ],
        booking: "Wed 2:30 pm",
      }),
      mk({
        createdAt: ago(2, 1), matterLabel: "Wills and Probate", matterId: "wills-probate",
        source: "Google (organic)",
        attribution: { referrer: "https://www.google.com/", device: "mobile" },
        contact: { name: "Helen Kowalski", phone: "0422 019 883", email: "helen.k1958@outlook.com" },
        score: 58, band: "WARM",
        breakdown: { fit: 30, urgency: 8, value: 13, engagement: 12, urgentFlags: [] },
        answers: [
          { q: "What do you need a hand with?", a: "A loved one has passed away — probate or managing the estate" },
          { q: "What's your role?", a: "I'm the executor named in the will" },
          { q: "Estate value?", a: "$500,000 – $1.5 million" },
        ],
      }),
      mk({
        createdAt: ago(2, 8), matterLabel: "Property Law and Conveyancing", matterId: "property-conveyancing",
        contact: { name: "James O'Rourke", phone: "0455 210 664", email: "jorourke@live.com" },
        urgentFlags: ["Key property date within a week"],
        score: 76, band: "HOT",
        breakdown: { fit: 30, urgency: 24, value: 14, engagement: 12, urgentFlags: [] },
        answers: [
          { q: "What do you need?", a: "Buying a property" },
          { q: "What stage?", a: "I have a contract but haven't signed" },
          { q: "Any key dates?", a: "Yes — within the next week" },
        ],
        booking: "Requested times by email",
      }),
      mk({
        createdAt: ago(4), matterLabel: "Australian Consumer Law", matterId: "consumer-law",
        contact: { name: "Sofia Marinos", email: "sofia.marinos@hotmail.com", phone: "0466 118 902" },
        otherParty: "Prestige Auto Group",
        score: 49, band: "WARM",
        breakdown: { fit: 30, urgency: 8, value: 8, engagement: 11, urgentFlags: [] },
        answers: [
          { q: "Which side are you on?", a: "I bought a product or service and something's gone wrong" },
          { q: "Main issue?", a: "A refund, repair or warranty being refused" },
          { q: "How much is involved?", a: "$5,000 – $25,000" },
        ],
      }),
      mk({
        createdAt: ago(5, 4), matterLabel: "Commercial and Business Law", matterId: "commercial",
        contact: { name: "David Chen", phone: "0410 552 007", email: "dchen@chenimports.com.au" },
        callbackRequested: true,
        score: 55, band: "HOT",
        breakdown: { fit: 15, urgency: 8, value: 13, engagement: 8, urgentFlags: [] },
        answers: [],
        transcript: [
          { role: "assistant", text: "What kind of situation brings you here today?" },
          { role: "user", text: "I'd rather speak to someone" },
        ],
      }),
      mk({
        createdAt: ago(6), matterLabel: "Insurance Law", matterId: "insurance",
        contact: { name: "Robert Talbot", email: "rtalbot@bigpond.com", phone: "0428 774 190" },
        otherParty: "Southern Cross General Insurance",
        score: 41, band: "NURTURE",
        breakdown: { fit: 30, urgency: 8, value: 8, engagement: 10, urgentFlags: [] },
        answers: [
          { q: "What's happening?", a: "The insurer is delaying or not responding" },
          { q: "Type of policy?", a: "Home or property" },
          { q: "Amount?", a: "Under $10,000" },
        ],
      }),
      mk({
        createdAt: ago(8, 2), matterLabel: "Out of scope — Family law", matterId: null,
        contact: {}, outOfScope: true,
        score: 0, band: "REFER",
        answers: [{ q: "Situation described", a: "My ex and I are separating and I need help with a property settlement" }],
      }),
      mk({
        createdAt: ago(10), matterLabel: "Litigation and Dispute Resolution", matterId: "litigation",
        contact: { name: "Anna Petridis", email: "anna.petridis@gmail.com" },
        otherParty: "GreenSlope Landscaping",
        score: 38, band: "NURTURE",
        breakdown: { fit: 30, urgency: 8, value: 5, engagement: 6, urgentFlags: [] },
        answers: [
          { q: "What stage is the dispute at?", a: "A disagreement — nothing formal yet" },
          { q: "How much is at stake?", a: "Under $20,000" },
        ],
      }),
    ];
  }

  /* ---------- Boot ---------- */

  function refresh() {
    const leads = loadLeads();
    renderStats(leads);
    renderTable(leads);
    renderChart(leads);
    renderBands(leads);
  }

  refresh();
  window.addEventListener("storage", refresh);
})();
