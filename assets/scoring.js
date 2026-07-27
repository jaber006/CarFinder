/* Client-side lead scoring for the prototype.
   Mirrors the rubric in config/scoring-prompt.md; in production the same rubric
   runs as a Claude API call over the full transcript (richer judgment, same bands). */

(function () {
  "use strict";

  function weightFor(config, name, fallback) {
    const d = (config.scoring && config.scoring.dimensions || []).find((x) =>
      x.name.toLowerCase().includes(name)
    );
    return d ? d.weight : fallback;
  }

  function bandMin(config, label, fallback) {
    const b = (config.scoring && config.scoring.bands || []).find((x) => x.label === label);
    return b && b.minScore >= 0 ? b.minScore : fallback;
  }

  const NEUTRAL_VALUE = /not sure|not really about money|not applicable/i;

  function score(state, config) {
    const wFit = weightFor(config, "fit", 30);
    const wUrg = weightFor(config, "urgency", 30);
    const wVal = weightFor(config, "value", 25);
    const wEng = weightFor(config, "engagement", 15);

    // Out-of-scope overrides everything.
    if (state.outOfScope) {
      return { score: 0, band: "REFER", breakdown: { fit: 0, urgency: 0, value: 0, engagement: 0, urgentFlags: [] } };
    }

    // Matter fit
    const fit = state.matter ? 1 : state.needsReview ? 0.6 : 0.5;

    // Urgency — statutory-deadline flags matched during the conversation
    const flags = state.urgentFlags || [];
    const urgency = flags.length >= 2 ? 1 : flags.length === 1 ? 0.8 : 0.25;

    // Matter value — from the tagged amount/value question. Anchor points follow
    // the rubric (lowest 5, middle 13, second 19, top 25 → /25), and "Not sure"
    // scores 10/25 so declining to say never beats a disclosed low band.
    const VALUE_ANCHORS = [0.2, 0.52, 0.76, 1.0];
    let value = 0.4;
    if (state.matter) {
      const vq = state.matter.questions.find((q) => q.valueScale);
      if (vq) {
        const ans = state.answers.find((a) => a.qid === vq.id);
        if (ans && ans.optionIndex != null && vq.options) {
          if (NEUTRAL_VALUE.test(ans.a) || ans.optionIndex === vq.options.length - 1) {
            value = 0.4;
          } else {
            const concrete = vq.options.length - 1; // options before the neutral one
            const idx = Math.min(ans.optionIndex, concrete - 1);
            value = concrete === VALUE_ANCHORS.length
              ? VALUE_ANCHORS[idx]
              : 0.2 + 0.8 * (concrete > 1 ? idx / (concrete - 1) : 1);
          }
        }
      }
    }

    // Engagement — completion + contact quality (skipped questions don't count
    // against the visitor: only questions actually asked matter)
    const totalQ = state.askedCount || (state.matter ? state.matter.questions.length : 1);
    const completion = Math.min(1, state.answers.length / totalQ);
    const c = state.contact || {};
    const contactBits = [c.name, c.email, c.phone].filter(Boolean).length;
    const engagement = 0.5 * completion + 0.5 * (contactBits / 3);

    const pts = {
      fit: Math.round(fit * wFit),
      urgency: Math.round(urgency * wUrg),
      value: Math.round(value * wVal),
      engagement: Math.round(engagement * wEng),
    };
    const total = pts.fit + pts.urgency + pts.value + pts.engagement;

    // Banding, per routing rules:
    // - contact details are the gate: no reachable contact -> NURTURE at best
    // - urgency triggers and explicit callback requests override the maths
    const hasContact = !!(c.name && (c.phone || c.email));
    let band;
    if (!hasContact) {
      band = "NURTURE";
    } else if (state.callbackRequested || flags.length > 0) {
      band = "HOT";
    } else if (total >= bandMin(config, "HOT", 75)) {
      band = "HOT";
    } else if (total >= bandMin(config, "WARM", 45)) {
      band = "WARM";
    } else {
      band = "NURTURE";
    }

    return { score: total, band, breakdown: Object.assign({ urgentFlags: flags }, pts) };
  }

  window.SLPScoring = { score };
})();
