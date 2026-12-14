// Content script for s.to: same platform and URL scheme as aniworld.to,
// with the "/serie/<slug>" prefix (the old "/serie/stream/<slug>" form
// still works).

(function () {
  window.streamseekerBadges.runSeriesScript({ stream: "sto", segment: "serie" });
})();
