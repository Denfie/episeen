// Shared helpers for the stream content scripts.
//
// On pages of the 2026 platform layout (aniworld.to) the controls are
// embedded into the page itself:
//   - two extra round tiles in the site's action row (.series-tiles):
//     favorite toggle and "add to collection" (opens the scope modal)
//   - a status card styled like the site's own cards
// Pages without that row (s.to, future layout changes) get the floating
// bottom-right overlay instead, so the controls never disappear.
//
// Per-stream scripts only provide the stream name + URL segment and call
// window.streamseekerBadges.runSeriesScript({...}).

(function () {
  const iconUrl = (name) => chrome.runtime.getURL(`icons/svg/${name}.svg`);

  const svgCache = new Map();
  async function fetchSvg(name) {
    if (svgCache.has(name)) return svgCache.get(name);
    const promise = chrome.runtime.sendMessage({ type: "streamseeker:svg", name })
      .then((response) => {
        if (!response || !response.svg) throw new Error(`icon ${name} missing`);
        return response.svg;
      });
    svgCache.set(name, promise);
    return promise;
  }
  async function injectSvg(el, name) {
    try { el.innerHTML = await fetchSvg(name); }
    catch { el.textContent = "●"; }
  }

  // ----- Small DOM helpers --------------------------------------------

  function el(tag, props = {}, children = []) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else if (k === "on") for (const [ev, fn] of Object.entries(v)) node.addEventListener(ev, fn);
      else if (k === "style") Object.assign(node.style, v);
      else if (/^on[A-Z]/.test(k) && typeof v === "function") {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      }
      else node.setAttribute(k, v);
    }
    for (const c of children) if (c) node.appendChild(c);
    return node;
  }

  async function makeIconButton({ icon, label, title, cls = "", onClick }) {
    const btn = el("button", {
      class: `streamseeker-btn ${cls}`.trim(),
      title: title || "",
      type: "button",
      on: { click: onClick ? (ev) => { ev.preventDefault(); ev.stopPropagation(); onClick(ev, btn); } : undefined },
    });
    const iconHolder = el("span");
    btn.appendChild(iconHolder);
    if (icon) injectSvg(iconHolder, icon);
    if (label) btn.appendChild(el("span", { text: label }));
    return btn;
  }

  // ----- Toast --------------------------------------------------------

  function toast(message, { error = false } = {}) {
    const node = el("div", {
      class: `streamseeker-toast ${error ? "streamseeker-toast--error" : ""}`.trim(),
      text: message,
    });
    document.body.appendChild(node);
    setTimeout(() => node.remove(), 2600);
  }

  // ----- State helpers ------------------------------------------------

  function aggregateSeasons(state) {
    const seasons = state && state.seasons ? Object.values(state.seasons) : [];
    const agg = { total: 0, downloaded: 0, queued: 0, waiting: 0, skipped: 0, failed: 0 };
    for (const s of seasons) {
      agg.total += s.total || 0;
      agg.downloaded += s.downloaded || 0;
      agg.queued += s.queued || 0;
      agg.waiting += s.waiting || 0;
      agg.skipped += s.skipped || 0;
      agg.failed += s.failed || 0;
    }
    return agg;
  }

  function downloadStatusClass(agg) {
    if (agg.failed > 0) return "streamseeker-btn--danger";
    if (agg.queued > 0) return "streamseeker-btn--warn";
    if (agg.total > 0 && agg.downloaded >= agg.total) return "streamseeker-btn--success";
    return "";
  }

  // ----- Page parsing ---------------------------------------------------

  // aniworld.to and s.to share one URL scheme:
  //   /<segment>/<slug>[/staffel-N[/episode-M]]
  // Season 0 holds movies/specials. The pre-2026 "/<segment>/stream/<slug>"
  // form and old movie URLs ("/filme/film-N") are accepted for deep links.
  function parsePlatformLocation(segment) {
    const path = location.pathname;
    const m = path.match(new RegExp(`^/${segment}/(?:stream/)?([^/]+)`));
    if (!m) return null;
    const num = (re) => {
      const hit = path.match(re);
      return hit ? parseInt(hit[1], 10) : null;
    };
    return {
      slug: m[1],
      season: num(/\/staffel-(\d+)/),
      episode: num(/\/episode-(\d+)/),
      isMovie: /\/filme\/film-\d+/.test(path),
    };
  }

  // Series title, not the episode title: on episode pages the <h1> is the
  // episode name, the series name sits in the info card.
  function findPlatformTitle() {
    for (const sel of [".series-info-card__title", ".series-hero__title", ".series-title h1", "h1"]) {
      const node = document.querySelector(sel);
      const text = node && node.textContent.trim();
      if (text) return text;
    }
    return "(Serie)";
  }

  function seasonLabel(season) {
    return season === 0 ? "Filme" : `Staffel ${season}`;
  }

  function positionLabel(info) {
    if (info.season == null) return null;
    const ep = info.episode ? ` · E${info.episode}` : "";
    return info.season === 0 ? `Filme${ep}` : `S${info.season}${ep}`;
  }

  // ----- Overlay ------------------------------------------------------

  function removeOverlay() {
    for (const node of document.querySelectorAll(".streamseeker-overlay, .streamseeker-native, .streamseeker-modal-backdrop")) {
      node.remove();
    }
  }

  async function toggleFavorite(options, info, state) {
    const key = `${options.stream}::${info.slug}`;
    try {
      if (state.favorite) await window.streamseekerApi.favoritesRemove(key);
      else await window.streamseekerApi.favoritesAdd(options.stream, info.slug);
      state.favorite = !state.favorite;
      toast(state.favorite ? "Zu Favoriten hinzugefügt" : "Aus Favoriten entfernt");
      await refresh(options, info);
    } catch (err) {
      toast(String(err), { error: true });
    }
  }

  function addLabel(options) {
    return options.isMovie ? "Film zur Sammlung hinzufügen…" : "Zur Sammlung hinzufügen…";
  }

  // ----- Native integration ---------------------------------------------

  // Adds our controls with the site's own classes, in this order:
  // - aniworld: tiles in every .series-tiles row (one per breakpoint,
  //   hidden ones stay hidden) and a status card below the sidebar's
  //   season/episode card, elsewhere after the tile row's container
  // - s.to episode page (no tile row): status card with a favorite button
  //   below the sidebar's season/episode box
  // - s.to series page: glass buttons next to the header's trailer button
  //   and the status card at the end of the header column
  // Returns false when none of these exist, so the caller falls back to
  // the overlay.
  function renderNative(options, info, state, title) {
    const agg = aggregateSeasons(state);
    const status = downloadStatusClass(agg).replace("streamseeker-btn--", "");
    const favorite = {
      icon: favoriteIcon(state.favorite),
      label: "Favorit",
      title: state.favorite ? "Aus Favoriten entfernen" : "Als Favorit merken",
      active: state.favorite,
      onClick: () => toggleFavorite(options, info, state),
    };
    const save = {
      icon: collectIcon(seriesStatus(agg)),
      label: "Sichern",
      title: "Lokal sichern",
      dot: status,
      onClick: () => openDownloadModal(options, info, state, title),
    };
    const card = (withFavorite) =>
      buildStatusCard(options, info, state, agg, title, withFavorite ? favorite : null);

    const rows = [...document.querySelectorAll(".series-tiles")];
    if (rows.length) {
      for (const row of rows) {
        row.appendChild(makeTile(favorite));
        row.appendChild(makeTile(save));
        const host = row.closest(".series-cta") || row;
        const side = host.closest(".episode-layout__side");
        const navCard = side && side.querySelector("#season-nav, #episode-nav");
        const anchor = (navCard && navCard.parentElement) || host;
        anchor.insertAdjacentElement("afterend", card(false));
      }
      return true;
    }

    const sideNav = [...document.querySelectorAll("#season-nav, #episode-nav")]
      .find((nav) => nav.offsetParent !== null && nav.closest(".col-md-4, .col-lg-3"));
    if (sideNav) {
      sideNav.parentElement.insertAdjacentElement("afterend", card(true));
      return true;
    }

    const heading = document.querySelector("h1");
    const header = heading && heading.parentElement;
    if (header && header.querySelector(".series-description")) {
      const trailer = header.querySelector(":scope > .btn.float-end");
      const buttons = [makeHeaderButton(save), makeHeaderButton(favorite)];
      if (trailer) for (const btn of buttons) trailer.insertAdjacentElement("afterend", btn);
      else for (const btn of buttons) header.prepend(btn);
      const headerCard = card(false);
      headerCard.classList.add("streamseeker-card--header");
      header.appendChild(headerCard);
      return true;
    }
    return false;
  }

  // Glass button like the site's header buttons (e.g. "Trailer").
  function makeHeaderButton({ icon, label, title, active = false, dot = "", onClick }) {
    const btn = el("button", {
      class: `btn btn-glass btn-compact float-end streamseeker-native streamseeker-head-btn${active ? " is-active" : ""}`,
      type: "button",
      "data-tip": title,
      "aria-label": title,
      "aria-pressed": String(active),
      on: { click: (ev) => { ev.preventDefault(); onClick(); } },
    });
    const iconHolder = el("span", { class: "streamseeker-head-btn__icon", "aria-hidden": "true" });
    btn.appendChild(iconHolder);
    btn.appendChild(el("span", { text: label }));
    if (dot) btn.appendChild(el("span", { class: `streamseeker-tile__dot streamseeker-tile__dot--${dot}` }));
    injectSvg(iconHolder, icon);
    return btn;
  }

  // Per-episode status from the daemon or null: "downloaded", "queued"
  // (being saved right now), "waiting" (pending or paused in the queue),
  // "skipped", "failed".
  function episodeStatus(state, season, episode) {
    const s = ((state && state.seasons) || {})[String(season)];
    return (s && s.episodes && s.episodes[String(episode)]) || null;
  }

  // One icon family in a TV frame; the icon alone shows the state:
  // plus = not collected, three dots = waiting, loading bar = being saved,
  // green check = collected, orange arrows = skipped, red exclamation mark =
  // problem. Only finished states are colored. Favorites: star, filled when
  // set.
  const ICON = {
    collect: "streamseeker-collect",
    waiting: "streamseeker-collect-waiting",
    collecting: "streamseeker-collecting",
    collected: "streamseeker-collected",
    skipped: "streamseeker-collect-skipped",
    failed: "streamseeker-collect-failed",
    favorite: "streamseeker-favorite",
    favoriteActive: "streamseeker-favorite-active",
  };
  const EPISODE_STATUS = {
    waiting: { text: "Wartet", icon: ICON.waiting },
    queued: { text: "Wird gesichert", icon: ICON.collecting },
    downloaded: { text: "Gesammelt", icon: ICON.collected },
    skipped: { text: "Übersprungen", icon: ICON.skipped },
    failed: { text: "Problem", icon: ICON.failed },
  };
  const collectIcon = (status) => (EPISODE_STATUS[status] || { icon: ICON.collect }).icon;
  // Tooltip and accessible name: the state, since the icon carries it alone.
  const collectLabel = (subject, status) =>
    EPISODE_STATUS[status] ? `${subject}: ${EPISODE_STATUS[status].text}` : `${subject} sichern`;
  // One status for a whole series, from aggregateSeasons().
  const seriesStatus = (agg) => {
    if (agg.total > 0 && agg.downloaded >= agg.total) return "downloaded";
    if (agg.queued > 0) return "queued";
    if (agg.waiting > 0) return "waiting";
    if (agg.failed > 0) return "failed";
    if (agg.skipped > 0) return "skipped";
    return null;
  };
  const favoriteIcon = (active) => (active ? ICON.favoriteActive : ICON.favorite);

  function makeTile({ icon, label, title, active = false, dot = "", onClick }) {
    const tile = el("a", {
      class: `series-tile streamseeker-native streamseeker-tile${active ? " is-active" : ""}`,
      href: "#",
      role: "button",
      // data-tip: the site renders its own tooltip for it (like its tiles).
      "data-tip": title,
      "aria-label": title,
      "aria-pressed": String(active),
      on: { click: (ev) => { ev.preventDefault(); ev.stopPropagation(); onClick(); } },
    });
    const iconHolder = el("span", { class: "series-tile__icon" });
    tile.appendChild(iconHolder);
    tile.appendChild(el("span", { class: "series-tile__label", text: label }));
    if (dot) tile.appendChild(el("span", { class: `streamseeker-tile__dot streamseeker-tile__dot--${dot}` }));
    injectSvg(iconHolder, icon);
    return tile;
  }

  // Status card, built like the site's rating card: title and subline on
  // the left, square icon buttons (rating-card__btn) on the right, a muted
  // hint link at the bottom. Reuses the site's classes so it looks like part
  // of the page; the streamseeker-* classes add layout and serve as fallback styling.
  // favorite: when set ({icon, title, active, onClick}), the collection row
  // gets a favorite button too (pages without their own favorite control).
  function buildStatusCard(options, info, state, agg, title, favorite = null) {
    const percent = agg.total > 0 ? Math.round((agg.downloaded / agg.total) * 100) : 0;
    const onEpisode = info.season != null && info.episode != null;
    const openModal = () => openDownloadModal(options, info, state, title);

    const iconButton = (icon, label, onClick, active = false) => {
      const btn = el("button", {
        class: `rating-card__btn streamseeker-card__btn${active ? " is-active" : ""}`,
        type: "button",
        "data-tip": label,
        "aria-label": label,
        on: { click: onClick },
      });
      injectSvg(btn, icon);
      return btn;
    };

    const row = (heading, sub, buttons = [], headingClass = "") => el("div", { class: "streamseeker-card__row" }, [
      el("div", { class: "rating-card__head streamseeker-card__text" }, [
        el("span", { class: `rating-card__question streamseeker-card__label ${headingClass}`.trim(), text: heading }),
        sub,
      ]),
      buttons.length ? el("div", { class: "rating-card__actions streamseeker-card__actions" }, buttons) : null,
    ]);

    const parts = [];
    if (onEpisode) {
      const current = episodeStatus(state, info.season, info.episode);
      parts.push(row(
        `Diese Folge · ${positionLabel(info)}`,
        null,
        [iconButton(collectIcon(current), collectLabel("Diese Folge", current), openModal)],
      ));
      parts.push(el("div", { class: "streamseeker-card__divider" }));
    }

    const details = [agg.total > 0 ? `${agg.downloaded} von ${agg.total} Folgen` : collectionLabel(agg)];
    if (state.favorite) details.push("Favorit");
    if (agg.queued > 0) details.push(`${agg.queued} geplant`);
    if (agg.failed > 0) details.push(`${agg.failed} Problem${agg.failed === 1 ? "" : "e"}`);
    parts.push(row(
      "Episeen",
      el("span", { class: "rating-card__count streamseeker-card__count", text: details.join(" · ") }),
      [
        favorite ? iconButton(favorite.icon, favorite.title, favorite.onClick, favorite.active) : null,
        onEpisode ? null : iconButton(collectIcon(seriesStatus(agg)), addLabel(options), openModal),
      ].filter(Boolean),
      "streamseeker-brand",
    ));
    if (agg.total > 0) {
      parts.push(el("div", {
        class: "streamseeker-card__bar",
        role: "progressbar",
        "aria-valuemin": "0",
        "aria-valuemax": "100",
        "aria-valuenow": String(percent),
        "aria-label": "Fortschritt der lokalen Sammlung",
      }, [el("span", { style: { width: `${percent}%` } })]));
    }
    parts.push(el("button", {
      class: "rating-card__hint streamseeker-card__hint",
      type: "button",
      text: onEpisode ? "Andere Folgen oder ganze Staffel sichern…" : addLabel(options),
      on: { click: () => openDownloadModal(options, { ...info, episode: null }, state, title) },
    }));

    return el("section", { class: "rating-card streamseeker-native streamseeker-card", "aria-label": "Episeen: Sammlung" }, parts);
  }

  // ----- Episode table column ---------------------------------------------

  // Episode tables (rows are <tr onclick="window.location='…/episode-N'">)
  // get a last "Episeen" column: one button per episode whose icon shows the
  // state and that opens the modal preset to exactly this episode.
  function decorateEpisodeRows(options, info, state, title) {
    const currentSeason = location.pathname.match(/\/staffel-(\d+)/);
    const tables = new Set();
    for (const row of document.querySelectorAll('tr[onclick*="/episode-"]')) {
      const onclick = row.getAttribute("onclick") || "";
      const epMatch = onclick.match(/\/episode-(\d+)/);
      const seasonMatch = onclick.match(/\/staffel-(\d+)\//) || currentSeason;
      if (!epMatch || !seasonMatch) continue;
      const season = parseInt(seasonMatch[1], 10);
      const episode = parseInt(epMatch[1], 10);
      const status = episodeStatus(state, season, episode);

      const label = collectLabel(`${seasonLabel(season)}, Folge ${episode}`, status);
      const button = el("button", {
        class: "btn btn-glass streamseeker-row-btn",
        type: "button",
        "data-tip": label,
        "aria-label": label,
        on: {
          click: (ev) => {
            ev.preventDefault();
            ev.stopPropagation();  // the row itself navigates on click
            openDownloadModal(options, { ...info, season, episode }, state, title);
          },
        },
      });
      injectSvg(button, collectIcon(status));

      const cell = el("td", { class: "streamseeker-native streamseeker-ep-cell" }, [button]);
      cell.addEventListener("click", (ev) => ev.stopPropagation());
      row.appendChild(cell);
      const table = row.closest("table");
      if (table) tables.add(table);
    }

    // Matching header cell so the column lines up with the site's headers.
    for (const table of tables) {
      const headRow = table.querySelector("thead tr");
      if (!headRow) continue;
      const siteTh = headRow.querySelector("th:last-child");
      headRow.appendChild(el("th", {
        class: `streamseeker-native streamseeker-ep-head ${siteTh ? siteTh.className : ""}`.trim(),
        scope: "col",
        text: "Episeen",
      }));
    }
  }

  // Collapse state persists across page loads via localStorage so users who
  // minimise on one page aren't re-ambushed on every navigation.
  // ``null`` from explicitCollapsed() means "user never toggled here, fall
  // back to the daemon-side default" (stored in
  // ``streamseeker:overlay-default-collapsed``, refreshed each page load).
  const COLLAPSE_STORAGE_KEY = "streamseeker:overlay-collapsed";
  const DEFAULT_STORAGE_KEY = "streamseeker:overlay-default-collapsed";

  function explicitCollapsed() {
    try {
      const raw = localStorage.getItem(COLLAPSE_STORAGE_KEY);
      if (raw === "1") return true;
      if (raw === "0") return false;
      return null;
    } catch { return null; }
  }
  function setCollapsed(value) {
    try { localStorage.setItem(COLLAPSE_STORAGE_KEY, value ? "1" : "0"); }
    catch { /* private mode etc. — ignore */ }
  }
  function defaultCollapsed() {
    try {
      const raw = localStorage.getItem(DEFAULT_STORAGE_KEY);
      if (raw === "0") return false;
      // Treat unset as "true" — server-side default is true and the cache
      // gets refreshed on every page load below, so this only kicks in
      // before the first /settings response arrives.
      return true;
    } catch { return true; }
  }
  function isCollapsed() {
    const explicit = explicitCollapsed();
    return explicit === null ? defaultCollapsed() : explicit;
  }
  // Refresh the cached default from the daemon. Called once per page load
  // before the first overlay render so Setting changes propagate within
  // a page reload — no Chrome extension restart needed.
  async function refreshOverlayDefault() {
    try {
      const settings = await window.streamseekerApi.settingsGet();
      const value = !!(settings && settings.config &&
                       settings.config.overlay_collapsed_default);
      localStorage.setItem(DEFAULT_STORAGE_KEY, value ? "1" : "0");
    } catch { /* daemon down or no /settings — keep last cached value */ }
  }

  async function renderOverlay(options, info, state, title) {
    removeOverlay();
    // Colour host-page season/episode links based on collection state and
    // add the "Episeen" column to episode tables.
    applyLinkColouring(options, state);
    decorateEpisodeRows(options, info, state, title);
    if (renderNative(options, info, state, title)) return;

    const agg = aggregateSeasons(state);
    const collapsed = isCollapsed();

    const overlay = el("div", {
      class: `streamseeker-overlay ${collapsed ? "streamseeker-overlay--minimized" : ""}`.trim(),
    });
    if (collapsed) {
      overlay.title = "Klicken zum Öffnen";
      overlay.addEventListener("click", (ev) => {
        if (ev.target.closest(".streamseeker-overlay__toggle")) return;
        setCollapsed(false);
        renderOverlay(options, info, state, title);
      });
    }

    // Title row with collapse/expand toggle + colored status dot
    const dotCls = downloadStatusClass(agg).replace("streamseeker-btn--", "streamseeker-overlay__pill-dot--");
    const dot = el("span", { class: `streamseeker-overlay__pill-dot ${dotCls}`.trim() });
    const titleNode = el("div", { class: "streamseeker-overlay__title", text: title });
    const toggle = el("button", {
      class: "streamseeker-overlay__toggle",
      title: collapsed ? "Öffnen" : "Einklappen",
      type: "button",
      html: collapsed ? "+" : "−",
    });
    toggle.addEventListener("click", (ev) => {
      ev.stopPropagation();
      setCollapsed(!collapsed);
      renderOverlay(options, info, state, title);
    });
    const titleRow = el("div", { class: "streamseeker-overlay__row" }, [dot, titleNode, toggle]);

    // Meta row — subtle tracking-style info: stream, season/episode context,
    // collection progress. Download-specific wording stays out of here.
    const metaRow = el("div", { class: "streamseeker-overlay__meta" });
    metaRow.appendChild(el("span", { html: `<strong>${options.stream}</strong>` }));
    const position = positionLabel(info);
    if (position) metaRow.appendChild(el("span", { text: position }));
    metaRow.appendChild(el("span", { text: collectionLabel(agg) }));
    if (state.library) metaRow.appendChild(el("span", { text: "📚 in Sammlung" }));
    if (state.favorite) metaRow.appendChild(el("span", { text: "⭐ Favorit" }));

    // Primary action — favorite toggle. The only obvious button.
    const favBtn = await makeIconButton({
      icon: favoriteIcon(state.favorite),
      label: state.favorite ? "Entfernen" : "Merken",
      title: state.favorite
        ? "Von meinen Favoriten entfernen"
        : "Zu meinen Favoriten hinzufügen",
      cls: state.favorite ? "streamseeker-btn--primary streamseeker-btn--active" : "streamseeker-btn--primary",
      onClick: () => toggleFavorite(options, info, state),
    });

    // Discreet kebab menu — advanced actions (incl. download) live here.
    const kebab = makeKebab([
      {
        label: addLabel(options),
        onClick: () => openDownloadModal(options, info, state, title),
      },
    ]);

    const actionsRow = el("div", { class: "streamseeker-overlay__actions" }, [favBtn, kebab]);
    overlay.appendChild(titleRow);
    overlay.appendChild(metaRow);
    overlay.appendChild(actionsRow);

    document.body.appendChild(overlay);
  }

  function collectionLabel(agg) {
    if (agg.total > 0 && agg.downloaded >= agg.total) return "Sammlung komplett";
    if (agg.total > 0 && agg.downloaded > 0) return `${agg.downloaded}/${agg.total} in Sammlung`;
    if (agg.downloaded > 0) return `${agg.downloaded} gesammelt`;
    if (agg.queued > 0) return `${agg.queued} geplant`;
    if (agg.failed > 0) return `${agg.failed} Problem${agg.failed === 1 ? "" : "e"}`;
    return "Noch nichts gesammelt";
  }

  function makeKebab(items) {
    const wrap = el("div", { class: "streamseeker-kebab" });
    const btn = el("button", {
      class: "streamseeker-kebab__btn",
      type: "button",
      title: "Weitere Optionen",
      html: "⋮",
    });

    const menu = el("div", { class: "streamseeker-kebab__menu" });
    for (const item of items) {
      const opt = el("button", { type: "button", text: item.label });
      opt.addEventListener("click", (ev) => {
        ev.stopPropagation();
        menu.remove();
        item.onClick();
      });
      menu.appendChild(opt);
    }

    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      if (wrap.contains(menu)) {
        menu.remove();
      } else {
        wrap.appendChild(menu);
        // Close on outside click
        setTimeout(() => {
          const closer = (e) => {
            if (!wrap.contains(e.target)) {
              menu.remove();
              document.removeEventListener("click", closer);
            }
          };
          document.addEventListener("click", closer);
        }, 0);
      }
    });

    wrap.appendChild(btn);
    return wrap;
  }

  // ----- In-page link colouring --------------------------------------

  function applyLinkColouring(options, state) {
    // Clean any previous state first
    for (const a of document.querySelectorAll("a[data-streamseeker-state]")) {
      a.removeAttribute("data-streamseeker-state");
    }

    const seasons = (state && state.seasons) || {};

    // Season links — skip the link the user is currently on so the site's
    // own "active" styling wins. Skip anchors that also carry an episode
    // segment (those are episode links inside a season, handled below).
    for (const link of document.querySelectorAll('a[href*="/staffel-"]')) {
      const href = link.getAttribute("href") || "";
      if (href.includes("/episode-")) continue;
      if (isActiveLink(link)) continue;
      // Breadcrumbs show where the user is, not collection state.
      if (link.closest('.breadcrumb, nav[aria-label*="readcrumb" i]')) continue;
      const m = href.match(/\/staffel-(\d+)\/?(?:[?#]|$)/);
      if (!m) continue;
      const s = seasons[m[1]];
      const kind = classifySeasonLink(s);
      if (kind) link.setAttribute("data-streamseeker-state", kind);
    }

    // Episode anchors: instead of tinting the anchor (which on aniworld
    // can wrap an entire table row including the title + hoster columns),
    // wrap just the "Folge N" / "Episode N" / "N" text node inside the
    // anchor in our own span and tint that. This way unrelated text
    // (episode title etc.) stays untouched.
    //
    // Clean previous wraps first so refresh doesn't stack spans.
    for (const badge of document.querySelectorAll(".streamseeker-ep-badge")) {
      const parent = badge.parentNode;
      while (badge.firstChild) parent.insertBefore(badge.firstChild, badge);
      parent.removeChild(badge);
      if (parent.normalize) parent.normalize();
    }

    // Prefer the season the user is currently on (URL). If the page shows
    // episodes from multiple seasons (series landing page, search results)
    // we fall back to extracting the season from each anchor's href — so
    // all episodes get coloured consistently, no matter which page layout
    // the stream serves.
    const currentSeason = location.pathname.match(/\/staffel-(\d+)/);
    {
      const currentSeasonKey = currentSeason ? currentSeason[1] : null;
      const LABEL_RE = /^(?:Folge|Episode|Ep\.?|Film|Movie)?\s*\d+$/i;

      for (const link of document.querySelectorAll('a[href*="/episode-"]')) {
        if (isActiveLink(link)) continue;
        const href = link.getAttribute("href") || "";
        const m = href.match(/\/episode-(\d+)/);
        if (!m) continue;
        const seasonMatch = href.match(/\/staffel-(\d+)\//);
        const seasonKey = (seasonMatch && seasonMatch[1]) || currentSeasonKey;
        if (!seasonKey) continue;
        const s = seasons[seasonKey] || { episodes: {} };
        const epStatus = (s.episodes || {})[m[1]];
        if (!epStatus) continue;

        // Pill-style anchor whose whole text is just the episode label
        // (top "Episoden:"-pill bar). Tint the anchor directly so it stays
        // visually consistent with the site's pill styling instead of
        // nesting a second box inside.
        const fullText = (link.textContent || "").trim();
        if (LABEL_RE.test(fullText)) {
          link.setAttribute("data-streamseeker-state", epStatus);
          continue;
        }

        // Otherwise (table row anchor that wraps title/hoster too): find
        // the "Folge N" text node and wrap only that.
        const walker = document.createTreeWalker(link, NodeFilter.SHOW_TEXT);
        let node;
        while ((node = walker.nextNode())) {
          const text = node.textContent.trim();
          if (!text) continue;
          if (LABEL_RE.test(text)) {
            const badge = document.createElement("span");
            badge.className = "streamseeker-ep-badge";
            badge.setAttribute("data-streamseeker-state", epStatus);
            node.parentNode.insertBefore(badge, node);
            badge.appendChild(node);
            break;
          }
        }
      }

      // Clickable table rows (<tr onclick="window.location='…'">) are not
      // tinted here: decorateEpisodeRows() gives them a status column.
    }
  }

  function isActiveLink(link) {
    if (!link) return false;
    // Anchor points at the page the user is already on — let the site's
    // own active styling show through.
    if (link.pathname && link.pathname === location.pathname) return true;
    const ACTIVE = ".active, .current, .is-current, [aria-current]";
    if (link.matches(ACTIVE)) return true;
    return !!link.closest(ACTIVE);
  }

  function classifySeasonLink(s) {
    if (!s) return null;
    const total = s.total || 0;
    const dl = s.downloaded || 0;
    if (s.failed > 0) return "failed";
    if (total > 0 && dl >= total) return "downloaded";
    if (dl > 0) return "partial";
    if (s.queued > 0) return "queued";
    if (s.waiting > 0) return "waiting";
    if (s.skipped > 0) return "skipped";
    return null;
  }

  async function refresh(options, info) {
    try {
      const fresh = await window.streamseekerApi.libraryState(options.stream, info.slug);
      if (options.decorateState) options.decorateState(fresh, info);
      const title = options.findTitle ? options.findTitle() : info.slug;
      await renderOverlay(options, info, fresh, title);
    } catch (err) {
      console.warn("[streamseeker] refresh failed", err);
    }
  }

  // ----- Download modal ----------------------------------------------

  const MODE_SERIES = [
    { key: "missing", label: "Fehlende Episoden", detail: "Nur die, die noch fehlen", needs: [] },
    { key: "all", label: "Komplette Serie", detail: "Alle Staffeln, alle Episoden", needs: [] },
    { key: "season", label: "Komplette Staffel", detail: "Alle Episoden der gewählten Staffel", needs: ["season"] },
    { key: "season_from", label: "Staffel ab Episode", detail: "Gewählte Staffel ab dieser Episode", needs: ["season", "episode"] },
    { key: "from", label: "Ab Staffel/Episode", detail: "Ab hier bis Serien-Ende", needs: ["season", "episode"] },
    { key: "single", label: "Nur diese Episode", detail: "Eine einzelne Episode", needs: ["season", "episode"] },
  ];

  async function openDownloadModal(options, info, _state, title) {
    const api = window.streamseekerApi;
    const backdrop = el("div", { class: "streamseeker-modal-backdrop" });
    const modal = el("div", { class: "streamseeker-modal" });
    backdrop.appendChild(modal);
    backdrop.addEventListener("click", (ev) => {
      if (ev.target === backdrop) backdrop.remove();
    });
    const onKey = (ev) => {
      if (ev.key !== "Escape") return;
      backdrop.remove();
    };
    document.addEventListener("keydown", onKey);
    // Drop the key handler whenever the dialog leaves the page.
    new MutationObserver((_, observer) => {
      if (backdrop.isConnected) return;
      document.removeEventListener("keydown", onKey);
      observer.disconnect();
    }).observe(document.body, { childList: true });
    backdrop.setAttribute("role", "dialog");
    backdrop.setAttribute("aria-modal", "true");

    modal.appendChild(el("h2", { text: title }));

    if (options.isMovie) {
      modal.appendChild(el("p", { class: "subtle", text: "Was soll passieren?" }));
      const movieState = { intent: "download" };
      modal.appendChild(buildIntentToggle(movieState, () => {}));
      const submit = el("button", { class: "btn btn-primary streamseeker-btn streamseeker-btn--primary", text: "Hinzufügen", type: "button" });
      submit.addEventListener("click", async () => {
        backdrop.remove();
        const payload = {
          stream: options.stream, slug: info.slug,
          type: "filme", scope: "single", season: 0, episode: 1,
        };
        try {
          if (movieState.intent === "mark") {
            await api.libraryMark(payload);
            toast("Als vorhanden markiert");
          } else {
            await api.queueAdd(payload);
            toast("Film – wird gesammelt");
          }
          refresh(options, info);
        } catch (err) { toast(String(err), { error: true }); }
      });
      modal.appendChild(el("div", { class: "streamseeker-modal__footer" }, [
        el("button", { class: "btn btn-glass streamseeker-btn", text: "Abbrechen", type: "button",
          onClick: () => backdrop.remove() }),
        submit,
      ]));
      document.body.appendChild(backdrop);
      return;
    }

    // Series modal — load structure first
    modal.appendChild(el("p", { class: "subtle", text: "Struktur wird geladen…" }));
    document.body.appendChild(backdrop);

    let structure;
    try {
      // Pass season/episode from the URL so the daemon's language lookup
      // hits the actual episode the user is viewing — a series like
      // "Ascendance of a Bookworm" only gains a German dub from S3
      // onward, so without these hints the modal would show only the
      // subtitle tracks visible on S1E1.
      structure = await api.seriesStructure(
        options.stream, info.slug, info.season || 0, info.episode || 0,
      );
    } catch (err) {
      modal.innerHTML = "";
      modal.appendChild(el("h2", { text: title }));
      modal.appendChild(el("p", { class: "subtle", text: `Konnte Struktur nicht laden: ${err.message}` }));
      modal.appendChild(el("div", { class: "streamseeker-modal__footer" }, [
        el("button", { class: "btn btn-glass streamseeker-btn", text: "Schließen", type: "button",
          onClick: () => backdrop.remove() }),
      ]));
      return;
    }

    modal.innerHTML = "";
    modal.appendChild(el("h2", { text: title }));
    modal.appendChild(el("p", { class: "subtle", text: "Was soll in deine lokale Sammlung?" }));

    const seasons = structure.seasons || [];
    const languages = structure.languages || {};
    const providers = structure.providers || {};

    // State
    const state = {
      intent: "download",  // or "mark"
      mode: info.season != null && info.episode ? "single"
        : info.season != null ? "season" : "all",
      season: info.season != null ? info.season : (seasons.find((s) => s > 0) ?? seasons[0] ?? 0),
      episode: info.episode || 0,
      language: firstKey(languages, "de") || firstKey(languages),
      provider: firstKey(providers, "voe") || firstKey(providers),
      episodes: [],
    };

    modal.appendChild(buildIntentToggle(state, () => updateFields()));

    const modeList = el("div", { class: "streamseeker-modal__modes" });
    for (const mode of MODE_SERIES) {
      const row = el("label", { class: "streamseeker-modal__mode" }, [
        el("input", { type: "radio", name: "streamseeker-mode", value: mode.key,
          onChange: () => { state.mode = mode.key; updateFields(); } }),
        el("div", {}, [
          el("strong", { text: mode.label }),
          el("span", { class: "subtle", text: mode.detail }),
        ]),
      ]);
      if (state.mode === mode.key) row.querySelector("input").checked = true;
      modeList.appendChild(row);
    }
    modal.appendChild(modeList);

    // Season + episode fields
    const seasonField = buildSelect("Staffel", seasons.map((s) => [s, seasonLabel(s)]), state.season);
    const episodeField = buildSelect("Episode", [], state.episode);
    const languageField = buildSelect("Sprache",
      Object.entries(languages).map(([k, v]) => [k, v.title || k]), state.language);
    const providerField = buildSelect("Provider",
      Object.entries(providers).map(([k, v]) => [k, v.title || k]), state.provider);

    const fields = el("div", { class: "streamseeker-modal__fields" }, [
      seasonField.wrapper, episodeField.wrapper,
      languageField.wrapper, providerField.wrapper,
    ]);
    modal.appendChild(fields);

    seasonField.select.addEventListener("change", async () => {
      state.season = Number(seasonField.select.value) || 0;
      await loadEpisodes();
    });
    episodeField.select.addEventListener("change", () => {
      state.episode = Number(episodeField.select.value) || 0;
    });
    languageField.select.addEventListener("change", () => {
      state.language = languageField.select.value;
    });
    providerField.select.addEventListener("change", () => {
      state.provider = providerField.select.value;
    });

    async function loadEpisodes() {
      if (!state.season) { episodeField.setOptions([]); return; }
      episodeField.setOptions([["", "lädt…"]]);
      try {
        const res = await api.seriesEpisodes(options.stream, info.slug, state.season);
        state.episodes = res.episodes || [];
        episodeField.setOptions(state.episodes.map((e) => [e, `Episode ${e}`]), state.episode);
        if (!state.episodes.includes(state.episode) && state.episodes.length) {
          state.episode = state.episodes[0];
          episodeField.select.value = String(state.episode);
        }
      } catch (err) {
        episodeField.setOptions([["", "Fehler"]]);
      }
    }

    const submit = el("button", { class: "btn btn-primary streamseeker-btn streamseeker-btn--primary", text: "Zur Sammlung hinzufügen", type: "button" });

    function updateFields() {
      const mode = MODE_SERIES.find((m) => m.key === state.mode);
      const needs = new Set(mode.needs);
      seasonField.wrapper.style.display = needs.has("season") ? "" : "none";
      episodeField.wrapper.style.display = needs.has("episode") ? "" : "none";
      const markMode = state.intent === "mark";
      languageField.wrapper.style.display = markMode ? "none" : "";
      providerField.wrapper.style.display = markMode ? "none" : "";
      submit.textContent = markMode ? "Als vorhanden markieren" : "Zur Sammlung hinzufügen";
    }
    updateFields();
    await loadEpisodes();

    submit.addEventListener("click", async () => {
      backdrop.remove();
      const basePayload = {
        stream: options.stream,
        slug: info.slug,
        type: "staffel",
        scope: state.mode,
        season: state.season,
        episode: state.episode,
      };
      try {
        if (state.intent === "mark") {
          await api.libraryMark(basePayload);
          toast("Als vorhanden markiert");
        } else {
          // The daemon answers with the real enqueued count. Surface it so
          // a no-op (e.g. scope=missing on a fully-downloaded show, or the
          // scraper finding zero episodes) doesn't pretend to have queued
          // anything.
          const res = await api.queueAdd({
            ...basePayload,
            language: state.language,
            preferred_provider: state.provider,
          });
          const count = (res && typeof res.count === "number") ? res.count : null;
          if (count === 0) {
            toast("Nichts neues — alles schon vorhanden oder in der Queue", { error: true });
          } else if (count != null) {
            toast(`${count} ${count === 1 ? "Episode" : "Episoden"} eingereiht`);
          } else {
            toast("Zur Sammlung hinzugefügt");
          }
        }
        refresh(options, info);
      } catch (err) {
        toast(String(err), { error: true });
      }
    });

    modal.appendChild(el("div", { class: "streamseeker-modal__footer" }, [
      el("button", { class: "btn btn-glass streamseeker-btn", text: "Abbrechen", type: "button",
        onClick: () => backdrop.remove() }),
      submit,
    ]));
  }

  function buildIntentToggle(stateLike, onChange) {
    const toggle = el("div", { class: "streamseeker-modal__intent" });
    const options = [
      { key: "download", label: "⬇ Herunterladen", detail: "Download starten" },
      { key: "mark", label: "✓ Bestand markieren", detail: "Schon vorhanden, nicht laden" },
    ];
    for (const opt of options) {
      const btn = el("button", {
        type: "button",
        class: `streamseeker-modal__intent-btn ${stateLike.intent === opt.key ? "is-active" : ""}`.trim(),
      }, [
        el("strong", { text: opt.label }),
        el("span", { class: "subtle", text: opt.detail }),
      ]);
      btn.addEventListener("click", () => {
        stateLike.intent = opt.key;
        toggle.querySelectorAll(".streamseeker-modal__intent-btn").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        onChange();
      });
      toggle.appendChild(btn);
    }
    return toggle;
  }

  function firstKey(obj, preferred) {
    if (!obj) return undefined;
    const keys = Object.keys(obj);
    if (preferred && keys.includes(preferred)) return preferred;
    // Also match on common language aliases
    if (preferred === "de" && keys.includes("german")) return "german";
    if (preferred === "voe" && keys.includes("voe")) return "voe";
    return keys[0];
  }

  function buildSelect(label, options, initial) {
    const select = el("select", { class: "streamseeker-modal__select" });
    const wrapper = el("label", { class: "streamseeker-modal__field" }, [
      el("span", { class: "subtle", text: label }),
      select,
    ]);
    function setOptions(opts, value) {
      select.innerHTML = "";
      for (const [val, text] of opts) {
        const opt = document.createElement("option");
        opt.value = String(val);
        opt.textContent = text;
        select.appendChild(opt);
      }
      if (value !== undefined && value !== null) select.value = String(value);
    }
    setOptions(options, initial);
    return { wrapper, select, setOptions };
  }

  // ----- Main runner --------------------------------------------------

  // options: { stream, segment } plus optional overrides parseLocation(),
  // findTitle() and decorateState(state, info).
  async function runSeriesScript(streamOptions) {
    const options = {
      parseLocation: () => parsePlatformLocation(streamOptions.segment),
      findTitle: findPlatformTitle,
      ...streamOptions,
    };
    const info = options.parseLocation();
    if (!info || !info.slug) return;

    const alive = await window.streamseekerApi.isDaemonAlive();
    if (!alive) {
      toast("Episeen-Hintergrunddienst nicht erreichbar", { error: true });
      return;
    }

    // Pull the daemon's overlay-default-collapsed setting in parallel with
    // libraryState — small payload, runs once per page load.
    const [stateResult] = await Promise.all([
      window.streamseekerApi.libraryState(options.stream, info.slug)
        .catch((err) => { console.warn("[streamseeker] libraryState failed", err); return null; }),
      refreshOverlayDefault(),
    ]);
    if (stateResult === null) {
      toast("State konnte nicht geladen werden", { error: true });
      return;
    }
    const state = stateResult;

    if (options.decorateState) options.decorateState(state, info);

    const title = options.findTitle ? options.findTitle() : info.slug;
    await renderOverlay(options, info, state, title);

    // Episode totals grow while a show airs. Ask the daemon to re-check this
    // series (it skips entries checked within the last hours) and re-render
    // when something changed.
    if (state.library) {
      window.streamseekerApi.libraryCheck(options.stream, info.slug)
        .then((res) => {
          if (!res || !res.checked) return undefined;
          if (res.changed) chrome.runtime.sendMessage({ type: "streamseeker:refresh-badge" }).catch(() => {});
          return refresh(options, info);
        })
        .catch(() => { /* older daemon without the endpoint */ });
    }

    // Live updates — only re-render if something about this series actually changed
    const signatureOf = (s) =>
      JSON.stringify({ fav: s.favorite, lib: s.library, seasons: s.seasons || {} });
    let lastSignature = signatureOf(state);

    window.streamseekerApi.subscribeStatus(async () => {
      try {
        const fresh = await window.streamseekerApi.libraryState(options.stream, info.slug);
        const nextSig = signatureOf(fresh);
        if (nextSig === lastSignature) return;
        lastSignature = nextSig;
        if (options.decorateState) options.decorateState(fresh, info);
        const t = options.findTitle ? options.findTitle() : info.slug;
        await renderOverlay(options, info, fresh, t);
      } catch (_) { /* ignore */ }
    }, () => { /* ignore SSE errors */ });
  }

  window.streamseekerBadges = {
    iconUrl,
    fetchSvg,
    injectSvg,
    aggregateSeasons,
    runSeriesScript,
    toast,
  };
})();
