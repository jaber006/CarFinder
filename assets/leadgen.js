/* Lead-generation layer: attribution, conversion tracking, deep links,
   exit intent, after-hours awareness, fallback contact form.
   Loads before chat.js so window.SLPLead is available to it. */

(function () {
  "use strict";

  var ATTR_KEY = "slp_attribution";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Attribution ----------
     Captured once per session on the first landing so a lead can be traced
     back to the ad, keyword or referrer that produced it. Without this,
     ad spend can't be judged against booked calls. */

  function captureAttribution() {
    var stored;
    try { stored = JSON.parse(sessionStorage.getItem(ATTR_KEY)); } catch (e) { stored = null; }

    var q = new URLSearchParams(window.location.search);
    var hasPaidSignal = !!(q.get("gclid") || q.get("msclkid") || q.get("utm_source"));

    if (stored && stored.landedAt) {
      // First-touch wins, with one exception: a visitor who arrived direct and
      // later clicks an ad must be credited to that ad, not to "Direct".
      // Without this, paid clicks silently disappear from the numbers.
      var storedIsPaid = !!(stored.gclid || stored.msclkid || stored.utm_source);
      if (!hasPaidSignal || storedIsPaid) return stored;
    }
    var a = {
      landedAt: new Date().toISOString(),
      landingPage: window.location.pathname + window.location.search,
      referrer: document.referrer || "direct",
      utm_source: q.get("utm_source"),
      utm_medium: q.get("utm_medium"),
      utm_campaign: q.get("utm_campaign"),
      utm_term: q.get("utm_term"),
      utm_content: q.get("utm_content"),
      gclid: q.get("gclid"),      // Google Ads click id
      msclkid: q.get("msclkid"),  // Microsoft Ads click id
      device: window.matchMedia("(max-width: 640px)").matches ? "mobile" : "desktop"
    };
    try { sessionStorage.setItem(ATTR_KEY, JSON.stringify(a)); } catch (e) { /* private mode */ }
    return a;
  }

  var attribution = captureAttribution();

  // Human-readable source for the dashboard, derived from the attribution.
  function sourceLabel() {
    if (attribution.gclid || attribution.utm_source === "google") return "Google Ads";
    if (attribution.msclkid) return "Microsoft Ads";
    if (attribution.utm_source) return attribution.utm_source + (attribution.utm_campaign ? " / " + attribution.utm_campaign : "");
    var r = attribution.referrer;
    if (!r || r === "direct") return "Direct";
    if (/google\./i.test(r)) return "Google (organic)";
    if (/bing\./i.test(r)) return "Bing (organic)";
    if (/facebook|instagram/i.test(r)) return "Social";
    if (/sydneylegalpartners/i.test(r)) return "Main website";
    try { return "Referral — " + new URL(r).hostname; } catch (e) { return "Referral"; }
  }

  /* ---------- Conversion tracking ----------
     Vendor-neutral: pushes to dataLayer and gtag if present, so adding
     GA4/Google Ads later is a tag install with no code change. */

  var eventLog = [];
  function track(name, props) {
    var payload = Object.assign({ event: name, ts: Date.now() }, props || {});
    eventLog.push(payload);
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push(payload);
    if (typeof window.gtag === "function") window.gtag("event", name, props || {});
  }

  /* ---------- Business hours (Sydney) ---------- */
  function sydneyHour() {
    try {
      return parseInt(new Intl.DateTimeFormat("en-AU", {
        timeZone: "Australia/Sydney", hour: "numeric", hour12: false
      }).format(new Date()), 10);
    } catch (e) { return new Date().getHours(); }
  }
  function sydneyDay() {
    try {
      var d = new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Sydney", weekday: "short" }).format(new Date());
      return d.slice(0, 3);
    } catch (e) { return ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][new Date().getDay()]; }
  }
  function withinBusinessHours() {
    var day = sydneyDay(), h = sydneyHour();
    if (day === "Sat" || day === "Sun") return false;
    return h >= 9 && h < 17;
  }

  window.SLPLead = {
    attribution: attribution,
    sourceLabel: sourceLabel,
    track: track,
    events: function () { return eventLog.slice(); },
    withinBusinessHours: withinBusinessHours
  };

  track("page_view", { source: sourceLabel(), device: attribution.device });

  /* ---------- Wire up once the DOM and chat are ready ---------- */
  document.addEventListener("DOMContentLoaded", function () {

    /* Deep link: ?matter=debt-recovery opens the chat on that practice area.
       This is what per-practice-area ad campaigns point at. */
    var q = new URLSearchParams(window.location.search);
    var matter = q.get("matter");
    if (matter && window.SLPChat) {
      setTimeout(function () {
        window.SLPChat.open(matter);
        track("chat_opened", { trigger: "deep_link", matter: matter });
      }, 900);
    }

    /* Track every call tap — phone is a conversion, not a dead end. */
    document.querySelectorAll('a[href^="tel:"]').forEach(function (a) {
      a.addEventListener("click", function () {
        track("call_click", { source: sourceLabel(), placement: a.dataset.placement || "page" });
      });
    });

    /* Track chat opens from any button */
    document.querySelectorAll("[data-chat-open]").forEach(function (b) {
      b.addEventListener("click", function () { track("chat_opened", { trigger: "button" }); });
    });

    /* Exit intent (desktop): one attempt to recover an abandoning visitor. */
    if (!reduced && !window.matchMedia("(max-width: 640px)").matches) {
      var fired = false;
      document.addEventListener("mouseout", function (e) {
        if (fired || e.clientY > 12 || e.relatedTarget) return;
        if (sessionStorage.getItem("slp_nudge_done") || document.querySelector(".chat-panel.open")) return;
        fired = true;
        track("exit_intent");
        if (window.SLPNudge) window.SLPNudge("Before you go — got a legal question?", "Tell me what's going on and I'll get it in front of the right lawyer. Takes about a minute.");
      });
    }

    /* ---------- Fallback contact form ----------
       Not everyone will use a chat. This captures them into the same pipeline. */
    var form = document.getElementById("lead-form");
    if (form) {
      var status = document.getElementById("lead-form-status");
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        var data = new FormData(form);
        var name = (data.get("name") || "").toString().trim();
        var email = (data.get("email") || "").toString().trim();
        var phone = (data.get("phone") || "").toString().trim();
        var matterSel = (data.get("matter") || "").toString();
        var message = (data.get("message") || "").toString().trim();

        if (!name || (!email && !phone)) {
          status.textContent = "Please add your name and either an email or a phone number.";
          status.className = "form-status error";
          return;
        }

        var lead = {
          id: "F" + Math.random().toString(36).slice(2, 8).toUpperCase(),
          createdAt: new Date().toISOString(),
          matterId: matterSel || null,
          matterLabel: matterSel ? matterLabelFor(matterSel) : "Needs review",
          answers: message ? [{ qid: "message", q: "Message", a: message }] : [],
          urgentFlags: [],
          contact: { name: name, email: email, phone: phone },
          otherParty: null,
          callbackRequested: false,
          needsReview: !matterSel,
          outOfScope: false,
          score: 45,
          band: "WARM",
          breakdown: null,
          booking: null,
          source: "Contact form — " + sourceLabel(),
          attribution: attribution,
          transcript: []
        };
        saveLead(lead);
        track("lead_submitted", { method: "form", matter: matterSel || "unspecified", source: sourceLabel() });

        form.reset();
        status.textContent = withinBusinessHours()
          ? "Thanks " + name.split(" ")[0] + " — that's with the team. They'll be in touch shortly."
          : "Thanks " + name.split(" ")[0] + " — that's with the team. They'll see it first thing and be in touch.";
        status.className = "form-status ok";
      });
    }

    function matterLabelFor(id) {
      var m = (window.SLP_INTAKE && window.SLP_INTAKE.matterTypes || []).find(function (x) { return x.id === id; });
      return m ? m.label : "Needs review";
    }

    function saveLead(lead) {
      var key = "slp_leads_v1", leads = [];
      try {
        var v = JSON.parse(localStorage.getItem(key));
        leads = Array.isArray(v) ? v : [];
      } catch (e) { leads = []; }
      leads.unshift(lead);
      try { localStorage.setItem(key, JSON.stringify(leads)); } catch (e) { /* quota */ }
    }
  });
})();
