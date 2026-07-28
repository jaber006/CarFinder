/* Premium presentation layer: header behaviour, scroll reveals, hero parallax,
   masked headline lines, testimonial marquee, chat nudge.
   Pure enhancement — the page is fully functional without it. */

(function () {
  "use strict";

  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var isMobile = window.matchMedia("(max-width: 640px)").matches;

  /* ---------- Header: glass on scroll, hides going down, returns going up ---------- */
  var header = document.getElementById("site-header");
  var lastY = window.scrollY;
  function onScrollHeader() {
    var y = window.scrollY;
    header.classList.toggle("scrolled", y > 40);
    // Never hide near the top, while the chat is open, or when scrolling up.
    var chatOpen = document.querySelector(".chat-panel.open");
    if (y > 320 && y > lastY + 4 && !chatOpen) header.classList.add("hidden");
    else if (y < lastY - 4 || y < 320) header.classList.remove("hidden");
    lastY = y;
  }
  onScrollHeader();
  window.addEventListener("scroll", onScrollHeader, { passive: true });

  /* ---------- Masked, line-by-line headline reveal ---------- */
  // Splits the hero H1 into lines and italicises the closing question, which is
  // the emotional hook ("Sorting out an estate?").
  var h1 = document.getElementById("hero-headline");
  if (h1 && h1.textContent.trim()) {
    var parts = h1.textContent.split("?").map(function (s) { return s.trim(); }).filter(Boolean);
    if (parts.length > 1) {
      h1.textContent = "";
      parts.forEach(function (p, i) {
        var line = document.createElement("span");
        line.className = "h1-line";
        var inner = document.createElement("span");
        inner.className = "h1-inner" + (i === parts.length - 1 ? " h1-accent" : "");
        inner.textContent = p + "?";
        line.appendChild(inner);
        h1.appendChild(line);
      });
    }
  }

  /* ---------- Scroll reveals ---------- */
  var targets = document.querySelectorAll(".reveal, .reveal-stagger");
  if (reduced || !("IntersectionObserver" in window)) {
    targets.forEach(function (t) { t.classList.add("in"); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add("in");
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    targets.forEach(function (t) { io.observe(t); });

    // Anchor jumps and very fast scrolling can leap PAST a section before the
    // observer sees it — anything now above the viewport must still reveal.
    var sweep = function () {
      targets.forEach(function (t) {
        if (!t.classList.contains("in") && t.getBoundingClientRect().bottom < 0) {
          t.classList.add("in");
          io.unobserve(t);
        }
      });
    };
    window.addEventListener("scroll", sweep, { passive: true });
  }

  /* ---------- Hero parallax ---------- */
  var bg = document.getElementById("hero-bg");
  if (bg && !reduced) {
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var y = window.scrollY;
        if (y < window.innerHeight * 1.2) bg.style.transform = "translateY(" + y * 0.22 + "px)";
        ticking = false;
      });
    }, { passive: true });
  }

  /* ---------- Testimonial marquee (desktop only) ---------- */
  // render.js fills the grid, so wait a tick, then duplicate the set: the -50%
  // keyframe lands exactly on the clone boundary for a seamless loop.
  if (!reduced && !isMobile) {
    setTimeout(function () {
      var grid = document.getElementById("testi-grid");
      var viewport = grid && grid.closest(".testi-viewport");
      if (!grid || !viewport || grid.children.length < 3) return;
      viewport.classList.add("marquee");
      Array.prototype.slice.call(grid.children).forEach(function (c) {
        var clone = c.cloneNode(true);
        clone.setAttribute("aria-hidden", "true");
        grid.appendChild(clone);
      });
    }, 600);
  }

  /* ---------- Chat nudge ---------- */
  // Reusable so exit-intent (leadgen.js) can raise it with its own wording.
  window.SLPNudge = function (title, body) {
    if (sessionStorage.getItem("slp_nudge_done")) return;
    if (document.querySelector(".chat-panel.open") || document.querySelector(".chat-nudge")) return;

    var n = document.createElement("div");
    n.className = "chat-nudge";
    n.setAttribute("role", "button");
    n.tabIndex = 0;
    var strong = document.createElement("strong");
    strong.textContent = title;
    var p = document.createTextNode(body);
    var close = document.createElement("button");
    close.className = "chat-nudge-close";
    close.setAttribute("aria-label", "Dismiss");
    close.innerHTML = "&times;";
    n.append(strong, p, close);

    var dismiss = function () {
      sessionStorage.setItem("slp_nudge_done", "1");
      n.remove();
    };
    close.addEventListener("click", function (e) {
      e.stopPropagation();
      dismiss();
      if (window.SLPLead) window.SLPLead.track("nudge_dismissed");
    });
    var open = function () {
      dismiss();
      if (window.SLPLead) window.SLPLead.track("chat_opened", { trigger: "nudge" });
      window.SLPChat.open();
    };
    n.addEventListener("click", open);
    n.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
    });
    document.body.appendChild(n);
    if (window.SLPLead) window.SLPLead.track("nudge_shown");
    setTimeout(function () { if (document.body.contains(n)) dismiss(); }, 14000);
  };

  // One gentle invitation a few seconds in — dismissible, never repeats.
  setTimeout(function () {
    window.SLPNudge(
      "Not sure where to start?",
      "Tell me what's going on and I'll get you to the right lawyer — it takes about a minute."
    );
  }, 6000);
})();
