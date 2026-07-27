/* Fills the landing page from window.SLP_COPY. All user-visible text is set via
   textContent, so the copy data can never inject markup. */

(function () {
  "use strict";
  const COPY = window.SLP_COPY;

  const $ = (id) => document.getElementById(id);

  document.title = COPY.meta.title;
  document.querySelector('meta[name="description"]').setAttribute("content", COPY.meta.description);

  $("hero-headline").textContent = COPY.hero.headline;
  $("hero-sub").textContent = COPY.hero.subheadline;
  $("hero-cta-primary").textContent = COPY.hero.ctaPrimary;
  $("hero-cta-secondary").textContent = COPY.hero.ctaSecondary;

  const ICONS = {
    check: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M20 6 9 17l-5-5"/></svg>',
    scale: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3v18M8 21h8M6 7l-3 6a3.5 3.5 0 0 0 6 0L6 7zm12 0-3 6a3.5 3.5 0 0 0 6 0l-3-6zM4 7h16"/></svg>',
    dollar: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M14.5 9.2c-.5-.8-1.4-1.2-2.5-1.2-1.5 0-2.5.8-2.5 2s1.2 1.7 2.5 2c1.3.3 2.5.8 2.5 2s-1 2-2.5 2c-1.1 0-2-.4-2.5-1.2M12 6.5v11"/></svg>',
    clock: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>',
    chat: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 8.7 8.7 0 0 1-3.5-.7L3 21l1.8-4.3A8.4 8.4 0 1 1 21 11.5z"/></svg>',
    shield: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3l7 3v5c0 5-3.2 8.4-7 10-3.8-1.6-7-5-7-10V6l7-3z"/></svg>',
  };
  const WHY_ICONS = ["scale", "dollar", "chat", "shield", "clock"];

  const trustBar = $("trust-bar");
  COPY.trustBar.forEach((t) => {
    const item = document.createElement("div");
    item.className = "trust-item";
    item.innerHTML = ICONS.check;
    const s = document.createElement("span");
    s.textContent = t;
    item.appendChild(s);
    trustBar.appendChild(item);
  });

  const paGrid = $("pa-grid");
  COPY.practiceAreas.forEach((pa) => {
    const card = document.createElement("button");
    card.className = "pa-card";
    const h = document.createElement("h3");
    h.textContent = pa.title;
    const p = document.createElement("p");
    p.textContent = pa.blurb;
    const link = document.createElement("span");
    link.className = "pa-link";
    link.textContent = "Start here →";
    card.append(h, p, link);
    card.addEventListener("click", () => window.SLPChat.open(pa.id));
    paGrid.appendChild(card);
  });

  const whyGrid = $("why-grid");
  COPY.whyUs.forEach((w, i) => {
    const card = document.createElement("div");
    card.className = "why-card";
    const icon = document.createElement("div");
    icon.className = "why-icon";
    icon.innerHTML = ICONS[WHY_ICONS[i % WHY_ICONS.length]];
    const h = document.createElement("h3");
    h.textContent = w.title;
    const p = document.createElement("p");
    p.textContent = w.text;
    card.append(icon, h, p);
    whyGrid.appendChild(card);
  });

  // Co-founder profiles — content and photos from the firm's own Our Team page.
  const teamGrid = $("team-grid");
  if (teamGrid && COPY.team) {
    if (COPY.mission && $("team-mission")) $("team-mission").textContent = COPY.mission;
    COPY.team.forEach((m) => {
      const card = document.createElement("article");
      card.className = "team-card";
      const img = document.createElement("img");
      img.src = m.photo;
      img.alt = m.name + " — " + m.role;
      const body = document.createElement("div");
      body.className = "team-body";
      const h = document.createElement("h3");
      h.textContent = m.name;
      const role = document.createElement("span");
      role.className = "team-role";
      role.textContent = m.role;
      const q = document.createElement("blockquote");
      q.textContent = "“" + m.quote + "”";
      const creds = document.createElement("p");
      creds.className = "team-creds";
      creds.textContent = m.credentials;
      body.append(h, role, q, creds);
      card.append(img, body);
      teamGrid.appendChild(card);
    });
  }

  // No star graphics: the source reviews' ratings aren't verified, so the cards
  // carry only the (verbatim) words and the attribution.
  const testiGrid = $("testi-grid");
  COPY.testimonials.forEach((t) => {
    const card = document.createElement("div");
    card.className = "testi-card";
    const q = document.createElement("blockquote");
    q.textContent = "“" + t.quote + "”";
    const f = document.createElement("footer");
    const who = document.createElement("strong");
    who.textContent = t.author;
    f.appendChild(who);
    f.appendChild(document.createTextNode(t.source));
    card.append(q, f);
    testiGrid.appendChild(card);
  });

  const faqList = $("faq-list");
  COPY.faq.forEach((f) => {
    const d = document.createElement("details");
    const s = document.createElement("summary");
    s.textContent = f.q;
    const p = document.createElement("p");
    p.textContent = f.a;
    d.append(s, p);
    faqList.appendChild(d);
  });

  $("final-cta-sub").textContent =
    "Your free 15-minute clarity call is exactly that — free, friendly and obligation-free. Tell us what's going on and we'll explain your options.";
  $("final-cta-btn").textContent = COPY.hero.ctaPrimary;

  const legal = $("footer-legal");
  [COPY.disclaimers.pageFooter, COPY.disclaimers.privacyNote,
   "This page is a prototype demonstration and is not the firm's live website."].forEach((line) => {
    const p = document.createElement("p");
    p.textContent = line;
    legal.appendChild(p);
  });

  // Any element tagged data-chat-open opens the chat fresh
  document.querySelectorAll("[data-chat-open]").forEach((b) =>
    b.addEventListener("click", () => window.SLPChat.open())
  );
})();
