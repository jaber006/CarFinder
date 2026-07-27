/* Premium presentation layer: header state, scroll reveals, subtle hero parallax.
   Pure enhancement — the page is fully functional without it. */

(function () {
  "use strict";

  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Header: transparent over the dark hero, glass-white once scrolled.
  var header = document.getElementById("site-header");
  function headerState() {
    if (window.scrollY > 40) header.classList.add("scrolled");
    else header.classList.remove("scrolled");
  }
  headerState();
  window.addEventListener("scroll", headerState, { passive: true });

  // Scroll reveals.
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

  // Hero parallax — gentle, rAF-throttled, skipped for reduced motion.
  var bg = document.getElementById("hero-bg");
  if (bg && !reduced) {
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var y = window.scrollY;
        if (y < window.innerHeight * 1.2) {
          bg.style.transform = "translateY(" + y * 0.22 + "px)";
        }
        ticking = false;
      });
    }, { passive: true });
  }
})();
