// Content script for aniworld.to.
//
// URL shapes (2026 layout; the old "/anime/stream/<slug>" form still works):
//   /anime/<slug>
//   /anime/<slug>/staffel-N            (season 0 = movies/specials)
//   /anime/<slug>/staffel-N/episode-M

(function () {
  window.streamseekerBadges.runSeriesScript({ stream: "aniworldto", segment: "anime" });
})();
