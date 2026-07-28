/* Sydney Legal Partners — guided intake chat engine.
   Deterministic state machine driven by window.SLP_INTAKE + window.SLP_COPY.
   Production upgrade path: replace the scripted flow with the Claude API using
   config/system-prompt.md — the UI, storage and scoring layers stay the same. */

(function () {
  "use strict";

  const CONFIG = window.SLP_INTAKE;
  const COPY = window.SLP_COPY;
  const PHONE = "(02) 8201 3513";
  const STORE_KEY = "slp_leads_v1";

  const HUMAN_PATTERNS = /\b(human|real person|speak to (a |some)?one|talk to (a |some)?one|call me|phone me|ring me|actual lawyer|not a bot)\b/i;

  /* ---------- DOM scaffold ---------- */

  const launcher = el("button", "chat-launcher");
  launcher.setAttribute("aria-label", "Open chat — book your free clarity call");
  launcher.innerHTML = '<span class="pulse"></span>';
  launcher.appendChild(text_span(COPY.hero.ctaPrimary));
  const overlay = el("div", "chat-overlay");
  const panel = el("div", "chat-panel");
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Sydney Legal Partners intake assistant");
  panel.setAttribute("aria-modal", "true");
  panel.tabIndex = -1;

  const header = el("div", "chat-header");
  const avatar = el("div", "chat-avatar");
  avatar.textContent = "SLP"; // fallback if the monogram image can't load
  const mono = el("img");
  mono.alt = "";
  mono.src = "https://cdn.jsdelivr.net/gh/jaber006/CarFinder@slp-leadgen-assets/assets/img/slp-monogram.png";
  mono.addEventListener("error", () => mono.remove());
  avatar.appendChild(mono);
  const headInfo = el("div", "chat-header-info");
  const headName = el("strong");
  headName.textContent = "SLP Assistant";
  const headSub = el("small");
  headSub.textContent = "Online — replies instantly";
  headInfo.append(headName, headSub);
  const closeBtn = el("button", "chat-close");
  closeBtn.innerHTML = "&times;";
  closeBtn.setAttribute("aria-label", "Close chat");
  header.append(avatar, headInfo, closeBtn);

  const messages = el("div", "chat-messages");
  messages.setAttribute("aria-live", "polite");
  const footer = el("div", "chat-footer");
  const footerP = el("p");
  footerP.textContent =
    COPY.disclaimers.chatFooter +
    " Liability limited by a scheme approved under professional standards legislation. Prefer to talk? Call " + PHONE + ". ";
  const privacyLink = el("a");
  privacyLink.href = "https://sydneylegalpartners.com.au/privacy";
  privacyLink.target = "_blank";
  privacyLink.rel = "noopener";
  privacyLink.textContent = "Privacy policy";
  footerP.appendChild(privacyLink);
  footer.appendChild(footerP);

  panel.append(header, messages, footer);
  document.body.append(launcher, overlay, panel);

  function el(tag, cls) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    return n;
  }
  function text_span(t) {
    const s = document.createElement("span");
    s.textContent = t;
    return s;
  }

  /* ---------- Conversation state ---------- */

  let state = null;
  let started = false;
  let pendingInteraction = null; // removes chips/inputs once answered
  let gen = 0; // flow generation — a stale flow (restarted mid-typing-delay) halts at its next bot()
  const halted = () => new Promise(() => {}); // never resolves; stale async chain parks here

  function freshState() {
    return {
      matter: null,          // matterType object from config
      answers: [],           // {qid, q, a, optionIndex}
      urgentFlags: [],
      contact: {},
      otherParty: null,
      outOfScope: null,      // outOfScope entry if matched
      needsReview: false,
      callbackRequested: false,
      booking: null,
      transcript: [],        // {role, text}
    };
  }

  /* ---------- Message primitives ---------- */

  const scroll = () => { messages.scrollTop = messages.scrollHeight; };
  const delay = (ms) => new Promise((r) => setTimeout(r, ms));

  async function bot(textContent, ms) {
    const myGen = gen;
    const t = el("div", "typing");
    t.innerHTML = "<i></i><i></i><i></i>";
    messages.appendChild(t);
    scroll();
    await delay(ms || Math.min(350 + textContent.length * 6, 1100));
    t.remove();
    if (myGen !== gen) {
      console.warn("[SLPChat] stale flow parked (flow gen " + myGen + ", current " + gen + "):", textContent.slice(0, 40));
      return halted();
    }
    const m = el("div", "msg msg-bot");
    m.textContent = textContent;
    messages.appendChild(m);
    state.transcript.push({ role: "assistant", text: textContent });
    scroll();
  }

  function note(textContent) {
    const m = el("div", "msg msg-note");
    m.textContent = textContent;
    messages.appendChild(m);
    scroll();
  }

  function user(textContent) {
    const m = el("div", "msg msg-user");
    m.textContent = textContent;
    messages.appendChild(m);
    state.transcript.push({ role: "user", text: textContent });
    scroll();
  }

  function clearPending() {
    if (pendingInteraction) {
      pendingInteraction.remove();
      pendingInteraction = null;
    }
  }

  /* options: [{label, value, muted}] -> resolves {label, value, index} */
  function askChips(options) {
    return new Promise((resolve) => {
      const wrap = el("div", "chips");
      options.forEach((opt, index) => {
        const c = el("button", "chip" + (opt.muted ? " chip-muted" : ""));
        c.textContent = opt.label;
        c.addEventListener("click", () => {
          clearPending();
          user(opt.label);
          resolve({ label: opt.label, value: opt.value, index });
        });
        wrap.appendChild(c);
      });
      messages.appendChild(wrap);
      pendingInteraction = wrap;
      const first = wrap.querySelector(".chip");
      if (first && panel.classList.contains("open")) first.focus({ preventScroll: true });
      scroll();
    });
  }

  /* opts: {placeholder, multiline, validate(v) -> error|null} -> resolves string */
  function askText(opts) {
    return new Promise((resolve) => {
      const row = el("div", "chat-input-row");
      const input = el(opts.multiline ? "textarea" : "input");
      input.placeholder = opts.placeholder || "Type here…";
      if (opts.multiline) input.rows = 3;
      if (opts.type) input.type = opts.type;
      const send = el("button");
      send.setAttribute("aria-label", "Send");
      send.innerHTML =
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>';
      const err = el("div", "input-error");
      const submit = () => {
        const v = input.value.trim();
        const problem = opts.validate ? opts.validate(v) : v ? null : "Please type an answer.";
        if (problem) {
          err.textContent = problem;
          return;
        }
        clearPending();
        err.remove();
        user(v);
        resolve(v);
      };
      send.addEventListener("click", submit);
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey && !opts.multiline) {
          e.preventDefault();
          submit();
        }
      });
      row.append(input, send);
      const holder = el("div");
      holder.style.display = "contents";
      holder.append(row, err);
      messages.appendChild(holder);
      pendingInteraction = holder;
      input.focus();
      scroll();
    });
  }

  function summaryCard(pairs, title) {
    const card = el("div", "summary-card");
    const h = el("h4");
    h.textContent = title || "What I'll pass to the team";
    card.appendChild(h);
    const dl = el("dl");
    pairs.forEach(([k, v]) => {
      const dt = el("dt");
      dt.textContent = k;
      const dd = el("dd");
      dd.textContent = v;
      dl.append(dt, dd);
    });
    card.appendChild(dl);
    messages.appendChild(card);
    scroll();
  }

  /* ---------- Flow ---------- */

  async function begin(matterId) {
    gen++;
    state = freshState();
    clearPending();
    messages.innerHTML = "";
    note(COPY.disclaimers.chatIntro + " " + COPY.disclaimers.privacyNote);
    await bot("Hi there 👋 I'm the Sydney Legal Partners assistant. I'll take a few details so the right lawyer can look at your situation before your free 15-minute clarity call.", 500);

    if (matterId) {
      const matter = CONFIG.matterTypes.find((m) => m.id === matterId);
      const pa = COPY.practiceAreas.find((p) => p.id === matterId);
      if (matter) {
        if (pa && pa.hook) await bot(pa.hook);
        state.matter = matter;
        return runMatterQuestions();
      }
    }
    return chooseMatter();
  }

  async function chooseMatter() {
    await bot("What kind of situation brings you here today?");
    const options = CONFIG.matterTypes.map((m) => ({ label: m.label, value: m.id }));
    options.push({ label: "Something else", value: "__other__", muted: true });
    options.push({ label: "I'd rather speak to someone", value: "__human__", muted: true });
    const pick = await askChips(options);

    if (pick.value === "__human__") return humanPath();
    if (pick.value === "__other__") return describeOther();

    state.matter = CONFIG.matterTypes.find((m) => m.id === pick.value);
    return runMatterQuestions();
  }

  async function describeOther() {
    await bot("No problem — tell me a little about what's going on, in your own words. Just the situation, no need for detail you'd rather save for the lawyer.");
    const desc = await askText({ placeholder: "e.g. A builder walked off the job halfway through…", multiline: true });
    state.answers.push({ qid: "description", q: "Situation described", a: desc });

    if (HUMAN_PATTERNS.test(desc)) return humanPath();

    // Out-of-scope screen
    const oos = matchOutOfScope(desc);
    if (oos) return outOfScopePath(oos);

    // Try to match a practice area by keywords
    const matched = matchMatter(desc);
    if (matched) {
      const confirm = await (async () => {
        await bot("Thanks — that sounds like it could be " + (/^[aeiou]/i.test(matched.label) ? "an " : "a ") + matched.label + " matter. Did I get that right?");
        return askChips([
          { label: "Yes, that's it", value: "yes" },
          { label: "Not quite", value: "no", muted: true },
        ]);
      })();
      if (confirm.value === "yes") {
        state.matter = matched;
        checkUrgency(desc);
        return runMatterQuestions();
      }
    }
    state.needsReview = true;
    await bot("Got it — I'll make sure a lawyer reads exactly what you've written and works out the best way to help.");
    return contactCapture();
  }

  function shouldSkip(q) {
    if (!q.skipIf) return false;
    const prior = state.answers.find((a) => a.qid === q.skipIf.qid);
    return !!prior && prior.optionIndex != null && q.skipIf.optionIndexIn.includes(prior.optionIndex);
  }

  async function runMatterQuestions() {
    const m = state.matter;
    state.askedCount = 0;
    for (const q of m.questions) {
      if (shouldSkip(q)) continue;
      state.askedCount++;
      let answerText;
      let optionIndex = null;
      if (q.type === "choice" && q.options && q.options.length) {
        await bot(q.prompt);
        const opts = q.options.map((o) => ({ label: o, value: o }));
        const pick = await askChips(opts);
        answerText = pick.label;
        optionIndex = pick.index;
      } else {
        await bot(q.prompt);
        answerText = await askText({ placeholder: "Type your answer…", multiline: q.type === "longtext" });
        if (HUMAN_PATTERNS.test(answerText)) {
          state.answers.push({ qid: q.id, q: q.prompt, a: answerText });
          return humanPath();
        }
        // Never out-of-scope-screen conflict-check answers: they are third-party
        // NAMES ("Bailey Constructions"), not descriptions of the matter.
        if (!q.conflictCheck) {
          const oos = matchOutOfScope(answerText);
          if (oos) return outOfScopePath(oos);
        }
      }
      state.answers.push({ qid: q.id, q: q.prompt, a: answerText, optionIndex });
      if (q.conflictCheck) state.otherParty = answerText;
      checkUrgency(answerText, q);
    }
    return preContactSummary();
  }

  async function preContactSummary() {
    await bot("That's really helpful — thank you. Here's what I've got so far:");
    const pairs = [["Matter", state.matter ? state.matter.label : "For team review"]];
    state.answers.slice(0, 6).forEach((a) => {
      pairs.push([shorten(a.q, 34), shorten(a.a, 60)]);
    });
    summaryCard(pairs);
    await bot("Now — how can the team reach you?");
    return contactCapture();
  }

  async function contactCapture() {
    for (const cq of CONFIG.contactQuestions) {
      await bot(cq.prompt);
      const v = await askText({
        placeholder:
          cq.type === "email" ? "you@example.com" : cq.type === "phone" ? "04xx xxx xxx" : "Your name",
        type: cq.type === "email" ? "email" : cq.type === "phone" ? "tel" : "text",
        validate: validatorFor(cq.type),
      });
      // Config ids are "contact-name" etc.; scoring + dashboard use the short keys.
      state.contact[cq.id.replace(/^contact-/, "")] = v;
    }
    return finalise();
  }

  async function humanPath() {
    state.callbackRequested = true;
    await bot("Of course — happy to arrange that. Leave me your name and best contact number and one of the team will call you back, usually within one business day. If it can't wait, call us now on " + PHONE + ".");
    await bot("What's your name?");
    state.contact.name = await askText({ placeholder: "Your name", validate: validatorFor("text") });
    await bot("And the best number to reach you on?");
    state.contact.phone = await askText({ placeholder: "04xx xxx xxx", type: "tel", validate: validatorFor("phone") });
    return finalise();
  }

  async function outOfScopePath(oos) {
    state.outOfScope = oos;
    await bot(oos.response);
    await bot("Is there anything else — perhaps in one of our practice areas — I can help you with today?");
    const pick = await askChips([
      { label: "Yes, something else", value: "restart" },
      { label: "No, that's all", value: "end", muted: true },
    ]);
    if (pick.value === "restart") {
      // Fresh matter, fresh facts — the abandoned flow's answers must not
      // leak into the new enquiry's summary or scoring.
      state.outOfScope = null;
      state.matter = null;
      state.answers = [];
      state.urgentFlags = [];
      state.otherParty = null;
      state.needsReview = false;
      return chooseMatter();
    }
    // Referral demand is logged for analytics, but per the firm's data rules the
    // REFER record keeps only the area — no description, transcript or names
    // (these categories are the most likely to contain sensitive information).
    state.answers = [];
    state.transcript = [];
    state.otherParty = null;
    saveLead();
    await bot("No worries at all. Take care, and all the best getting it sorted.");
    offerRestart();
  }

  async function finalise() {
    const scored = window.SLPScoring.score(state, CONFIG);
    state.score = scored.score;
    state.band = scored.band;
    state.breakdown = scored.breakdown;
    const lead = saveLead();

    if (window.SLPLead) {
      window.SLPLead.track("lead_submitted", {
        method: "chat",
        matter: state.matter ? state.matter.id : "unspecified",
        band: state.band,
        score: state.score,
        source: window.SLPLead.sourceLabel(),
      });
    }

    const first = (state.contact.name || "").split(" ")[0] || "there";
    // Honest about when a human will actually see it.
    const afterHours = window.SLPLead && !window.SLPLead.withinBusinessHours();

    if (state.callbackRequested) {
      await bot("Thanks " + first + " — you're all set. One of the team will call you back on that number, usually within one business day. If it can't wait, call us now on " + PHONE + ".");
    } else if (afterHours && state.band === "HOT") {
      await bot("Thanks " + first + " — you're all set. It's outside office hours right now, but given what you've told me this goes to the top of the pile and the team will see it first thing.");
      await offerBooking(lead, true);
    } else if (state.band === "HOT") {
      await bot("Thanks " + first + " — you're all set. Given what you've told me, the team will treat this as a priority.");
      await offerBooking(lead, true);
    } else if (state.band === "WARM") {
      await bot("Thanks " + first + " — you're all set. The next step is your free 15-minute clarity call.");
      await offerBooking(lead, false);
    } else {
      await bot("Thanks " + first + " — I've passed everything to the team. You'll get an email shortly with some helpful information, and the team will be in touch to arrange your free clarity call.");
    }

    note("A copy of this conversation goes to the team so you won't have to repeat yourself. " + COPY.disclaimers.privacyNote);
    offerRestart();
  }

  async function offerBooking(lead, priority) {
    await bot(
      priority
        ? "You can lock in your free 15-minute clarity call right now — here are the earliest times:"
        : "Pick a time that suits you for your free 15-minute clarity call:"
    );
    const slots = demoSlots(priority).map((s) => ({ label: s, value: s }));
    slots.push({ label: "Email me some options instead", value: "__email__", muted: true });
    const pick = await askChips(slots);
    if (window.SLPLead) window.SLPLead.track("booking_offered", { priority: !!priority });
    if (pick.value === "__email__") {
      await bot("No problem — the team will email you a few times to choose from.");
      lead.booking = "Requested times by email";
      if (window.SLPLead) window.SLPLead.track("booking_email_requested");
    } else {
      lead.booking = pick.value;
      // Not "you're booked": the firm must run a conflict check before any
      // clarity call is confirmed, so the chat only ever requests a time.
      await bot("Lovely — I've requested " + pick.value + " for you. The team will confirm by email once they've run a quick internal check, usually the same business day. Talk soon!");
      if (window.SLPLead) window.SLPLead.track("booking_slot_selected", { slot: pick.value });
    }
    updateLead(lead);
  }

  function offerRestart() {
    const wrap = el("div", "chips");
    const c = el("button", "chip chip-muted");
    c.textContent = "Start a new enquiry";
    c.addEventListener("click", () => begin());
    wrap.appendChild(c);
    messages.appendChild(wrap);
    scroll();
  }

  /* ---------- Matching helpers ---------- */

  const escapeRegex = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  function matchOutOfScope(textValue) {
    // Whole-word/phrase matching: "charged with" must not fire on "the builder
    // charged me twice", "bail" must not fire on a party named "Bailey".
    return (CONFIG.outOfScope || []).find((o) =>
      (o.detectionHints || []).some((h) =>
        new RegExp("\\b" + escapeRegex(h) + "\\b", "i").test(textValue)
      )
    );
  }

  function matchMatter(textValue) {
    const lower = textValue.toLowerCase();
    let best = null;
    let bestHits = 0;
    for (const m of CONFIG.matterTypes) {
      const hits = (m.keywords || []).filter((k) => lower.includes(k.toLowerCase())).length;
      if (hits > bestHits) {
        best = m;
        bestHits = hits;
      }
    }
    return bestHits > 0 ? best : null;
  }

  function checkUrgency(answerText, q) {
    const m = state.matter;
    if (!m) return;
    const lower = answerText.toLowerCase();
    for (const trig of m.urgencyTriggers || []) {
      const keywords = trig.keywords || [];
      if (keywords.some((k) => lower.includes(k.toLowerCase()))) {
        if (!state.urgentFlags.includes(trig.label)) state.urgentFlags.push(trig.label);
      }
    }
    // Choice options explicitly marked urgent by index
    if (q && q.urgentOptions && q.urgentOptions.length) {
      const idx = q.options ? q.options.indexOf(answerText) : -1;
      if (idx >= 0 && q.urgentOptions.includes(idx)) {
        const label = q.urgentLabel || "Time-sensitive: " + shorten(answerText, 40);
        if (!state.urgentFlags.includes(label)) state.urgentFlags.push(label);
      }
    }
  }

  function validatorFor(type) {
    if (type === "email")
      return (v) => (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? null : "That email doesn't look quite right — mind checking it?");
    if (type === "phone")
      return (v) => {
        const digits = v.replace(/[^\d]/g, "");
        return digits.length >= 8 && digits.length <= 12 ? null : "That number doesn't look right — an Australian number works best.";
      };
    return (v) => (v.length >= 2 ? null : "Mind typing that again?");
  }

  function shorten(s, n) {
    return s.length > n ? s.slice(0, n - 1) + "…" : s;
  }

  function demoSlots(priority) {
    const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
    const out = [];
    const d = new Date();
    const tomorrow = new Date(Date.now() + 864e5).toDateString();
    let added = 0;
    while (out.length < 3) {
      d.setDate(d.getDate() + 1);
      const dow = d.getDay();
      if (dow === 0 || dow === 6) continue;
      const label = d.toDateString() === tomorrow ? "Tomorrow" : days[dow] + " " + d.getDate() + "/" + (d.getMonth() + 1);
      const times = priority ? ["9:30 am", "12:00 pm"] : ["10:00 am", "2:30 pm"];
      out.push(label + " " + times[added % 2]);
      added++;
    }
    return out;
  }

  /* ---------- Persistence ---------- */

  function loadLeads() {
    try {
      const v = JSON.parse(localStorage.getItem(STORE_KEY));
      return Array.isArray(v) ? v : [];
    } catch (e) {
      return [];
    }
  }

  function saveLead() {
    const leads = loadLeads();
    const lead = {
      id: "L" + Math.random().toString(36).slice(2, 8).toUpperCase(),
      createdAt: new Date().toISOString(),
      matterId: state.matter ? state.matter.id : null,
      matterLabel: state.outOfScope
        ? "Out of scope — " + state.outOfScope.area
        : state.matter
        ? state.matter.label
        : "Needs review",
      answers: state.answers,
      urgentFlags: state.urgentFlags,
      contact: state.contact,
      otherParty: state.otherParty,
      callbackRequested: state.callbackRequested,
      needsReview: state.needsReview,
      outOfScope: !!state.outOfScope,
      score: state.score != null ? state.score : 0,
      band: state.band || (state.outOfScope ? "REFER" : "NURTURE"),
      breakdown: state.breakdown || null,
      booking: state.booking,
      // Attribution travels with the lead so ad spend can be judged against
      // booked calls rather than clicks.
      source: window.SLPLead ? window.SLPLead.sourceLabel() : "Landing page chat",
      attribution: window.SLPLead ? window.SLPLead.attribution : null,
      transcript: state.transcript,
    };
    leads.unshift(lead);
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(leads));
    } catch (e) {
      // Quota/disabled storage must never break the visitor's flow — the
      // confirmation still shows and the office number is always in the footer.
    }
    return lead;
  }

  function updateLead(lead) {
    const leads = loadLeads();
    const i = leads.findIndex((l) => l.id === lead.id);
    if (i >= 0) {
      leads[i] = lead;
      try {
        localStorage.setItem(STORE_KEY, JSON.stringify(leads));
      } catch (e) { /* same: never break the flow over storage */ }
    }
  }

  /* ---------- Open/close wiring ---------- */

  function openChat(matterId) {
    overlay.classList.add("open");
    panel.classList.add("open");
    launcher.style.display = "none";
    if (!started || matterId) {
      started = true;
      begin(matterId);
    }
    panel.focus({ preventScroll: true });
  }

  function closeChat() {
    overlay.classList.remove("open");
    panel.classList.remove("open");
    launcher.style.display = "";
    launcher.focus({ preventScroll: true });
  }

  launcher.addEventListener("click", () => openChat());
  overlay.addEventListener("click", closeChat);
  closeBtn.addEventListener("click", closeChat);

  // Modal keyboard behaviour: Escape closes, Tab stays inside the panel.
  panel.addEventListener("keydown", (e) => {
    if (e.key === "Escape") return closeChat();
    if (e.key !== "Tab") return;
    const focusables = panel.querySelectorAll("button, input, textarea, a[href]");
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  });

  window.SLPChat = { open: openChat, close: closeChat };
  window.SLPChat._gen = () => gen;
})();
