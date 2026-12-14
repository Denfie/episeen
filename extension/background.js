// Service worker — central SSE multiplexer + daemon health proxy.
//
// Why this exists: Chrome limits HTTP/1.1 connections per origin to ~6.
// When several tabs each opened their own EventSource("/events"), the 7th
// tab onwards stalled in the browser's connection queue and never received
// the page-decoration data. This worker now owns the *single* SSE connection
// to the daemon and fans events out to all tabs via chrome.runtime ports.

import "./lib/api.js";

const BASE = "http://127.0.0.1:8765";

chrome.runtime.onInstalled.addListener(() => {
  console.log("[streamseeker] extension installed/updated");
});

// ---------- daemon health (existing API, unchanged signature) ------------

async function daemonAlive() {
  try {
    const response = await fetch(`${BASE}/status`, { method: "GET" });
    return response.ok;
  } catch (_) {
    return false;
  }
}

// ---------- "new episodes" badge on the toolbar icon ---------------------
//
// Number of series with unread updates (the popup's "Neu" tab) as a red
// badge; empty once everything is marked as read. Refreshed on worker start,
// every 5 minutes, and whenever the popup or a page reports a change.

function setUpdatesBadge(count) {
  chrome.action.setBadgeText({ text: count > 0 ? String(count) : "" });
}

async function refreshUpdatesBadge() {
  try {
    const rows = await globalThis.streamseekerApi.updatesList();
    setUpdatesBadge(Array.isArray(rows) ? rows.length : 0);
  } catch (_) {
    // Daemon not reachable: keep the last known badge.
  }
}

chrome.action.setBadgeBackgroundColor({ color: "#ef4444" });
chrome.action.setBadgeTextColor?.({ color: "#ffffff" });
refreshUpdatesBadge();

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg && msg.type === "streamseeker:updates-count") {
    setUpdatesBadge(Number(msg.count) || 0);
    return false;
  }
  if (msg && msg.type === "streamseeker:refresh-badge") {
    refreshUpdatesBadge();
    return false;
  }
  if (msg && msg.type === "streamseeker:daemon-alive") {
    daemonAlive().then((alive) => sendResponse({ alive }));
    return true; // async response
  }
  // Daemon requests relayed for content scripts (see lib/api.js).
  if (msg && msg.type === "streamseeker:api") {
    globalThis.streamseekerApi.request(msg.method, msg.path, msg.body).then(
      (data) => sendResponse({ data }),
      (err) => sendResponse({ error: err.message || String(err), status: err.status }),
    );
    return true;
  }
  if (msg && msg.type === "streamseeker:svg" && /^[a-z0-9-]+$/.test(msg.name || "")) {
    fetch(chrome.runtime.getURL(`icons/svg/${msg.name}.svg`))
      .then((r) => r.text())
      .then((svg) => sendResponse({ svg }), () => sendResponse({}));
    return true;
  }
  if (msg && msg.type === "streamseeker:sync-site-scripts") {
    syncSiteScripts().then(() => sendResponse({ ok: true }));
    return true;
  }
  return false;
});

// ---------- alternative site addresses ------------------------------------
//
// When a site's domain does not resolve, the user can enter another address
// (e.g. an IP) in the settings; the daemon stores it as <stream>_base_url.
// The manifest only covers the default domains, so the content scripts are
// registered for that address at runtime. The popup asks for the host
// permission when the address is saved; without it nothing is registered.

const SITE_SCRIPTS = {
  aniworldto: ["lib/api.js", "content_scripts/common.js", "content_scripts/aniworldto.js"],
  sto: ["lib/api.js", "content_scripts/common.js", "content_scripts/sto.js"],
};

// Serialized: two overlapping runs would register the same script id twice.
let siteScriptsSync = Promise.resolve();
function syncSiteScripts() {
  siteScriptsSync = siteScriptsSync.then(registerSiteScripts).catch((err) => {
    console.warn("[streamseeker] site script registration failed", err);
  });
  return siteScriptsSync;
}

async function registerSiteScripts() {
  let config;
  try {
    const resp = await fetch(`${BASE}/settings`, { cache: "no-store" });
    if (!resp.ok) return;
    config = (await resp.json()).config || {};
  } catch (_) {
    return; // daemon not reachable, keep the current registration
  }
  const scripts = [];
  for (const [stream, js] of Object.entries(SITE_SCRIPTS)) {
    const base = config[`${stream}_base_url`];
    if (!base) continue;
    const origin = `${base}/*`;
    if (!(await chrome.permissions.contains({ origins: [origin] }))) continue;
    scripts.push({
      id: `streamseeker-site-${stream}`,
      matches: [origin],
      js,
      css: ["content_scripts/overlay.css"],
      runAt: "document_idle",
    });
  }
  const current = await chrome.scripting.getRegisteredContentScripts();
  // Every dynamic registration of this extension is a site script; drop all
  // of them (also IDs from older versions) before registering anew.
  const ids = current.map((s) => s.id);
  if (ids.length) await chrome.scripting.unregisterContentScripts({ ids });
  if (scripts.length) await chrome.scripting.registerContentScripts(scripts);
}

syncSiteScripts();

// ---------- self-update via daemon-managed disk copy ---------------------
//
// The CLI's daemon syncs ~/.streamseeker/extension/ with the bundled source on
// every startup. When the on-disk version is newer than what we are running,
// chrome.runtime.reload() makes Chrome re-read the unpacked folder and
// transparently brings us up to that version. No user action needed.

function parseVersion(v) {
  if (!v) return [0];
  return v.split(".").map((s) => {
    const n = parseInt(s, 10);
    return Number.isFinite(n) ? n : 0;
  });
}

function isNewer(a, b) {
  const aa = parseVersion(a), bb = parseVersion(b);
  for (let i = 0; i < Math.max(aa.length, bb.length); i++) {
    const x = aa[i] || 0, y = bb[i] || 0;
    if (x > y) return true;
    if (x < y) return false;
  }
  return false;
}

async function checkForUpdate() {
  try {
    const resp = await fetch(`${BASE}/extension/version`, { cache: "no-store" });
    if (!resp.ok) return;
    const { version: onDisk } = await resp.json();
    const running = chrome.runtime.getManifest().version;
    if (isNewer(onDisk, running)) {
      console.log(
        `[streamseeker] reloading extension: ${running} → ${onDisk} (disk is newer)`
      );
      chrome.runtime.reload();
    }
  } catch (_) {
    // daemon not reachable — try again later
  }
}

// Check on SW startup (covers both fresh install and Chrome relaunches),
// and again every 5 minutes while the worker is alive.
chrome.runtime.onStartup.addListener(() => { checkForUpdate(); });
chrome.runtime.onInstalled.addListener(() => { checkForUpdate(); });
checkForUpdate();
chrome.alarms?.create?.("streamseeker:check-update", { periodInMinutes: 5 });
chrome.alarms?.onAlarm.addListener((alarm) => {
  if (alarm.name === "streamseeker:check-update") {
    checkForUpdate();
    refreshUpdatesBadge();
  }
});

// ---------- SSE multiplexer ----------------------------------------------

/** Active subscriber ports (one per content-script / popup that subscribed). */
const subscribers = new Set();

/** AbortController for the in-flight SSE fetch, or null if not connected. */
let sseAbort = null;

/** Backoff (ms) for reconnect; resets to 1s on any successful read. */
let backoff = 1000;

function broadcast(event, data) {
  for (const port of subscribers) {
    try {
      port.postMessage({ type: "streamseeker:event", event, data });
    } catch (_) {
      // Port disconnected mid-broadcast; will be cleaned up by onDisconnect.
    }
  }
}

async function pumpEvents(signal) {
  // Fetch the SSE stream and parse line-by-line. Standard SSE wire format:
  //   event: <name>\n
  //   data: <json>\n
  //   \n
  const resp = await fetch(`${BASE}/events`, {
    signal,
    headers: { Accept: "text/event-stream" },
    cache: "no-store",
  });
  if (!resp.ok || !resp.body) {
    throw new Error(`SSE upstream returned ${resp.status}`);
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let currentEvent = "message";
  let currentData = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    backoff = 1000;
    buf += decoder.decode(value, { stream: true });

    let nl;
    while ((nl = buf.indexOf("\n")) !== -1) {
      const line = buf.slice(0, nl).replace(/\r$/, "");
      buf = buf.slice(nl + 1);
      if (line === "") {
        if (currentData) {
          let parsed;
          try { parsed = JSON.parse(currentData); }
          catch (_) { parsed = currentData; }
          broadcast(currentEvent, parsed);
        }
        currentEvent = "message";
        currentData = "";
      } else if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        currentData += (currentData ? "\n" : "") + line.slice(5).trim();
      }
      // ignore "id:" / "retry:" / comments
    }
  }
}

async function ensureSseRunning() {
  if (sseAbort) return; // already connected (or connecting)
  const controller = new AbortController();
  sseAbort = controller;
  // Loop with backoff; only exits when subscribers go to zero.
  (async () => {
    while (subscribers.size > 0) {
      try {
        await pumpEvents(controller.signal);
      } catch (err) {
        if (controller.signal.aborted) return;
        // Connection closed unexpectedly — back off and retry.
        await new Promise((r) => setTimeout(r, backoff));
        backoff = Math.min(backoff * 2, 30000);
      }
    }
    // No more subscribers — let go of the connection.
    if (sseAbort === controller) sseAbort = null;
  })();
}

function stopSseIfIdle() {
  if (subscribers.size > 0) return;
  if (sseAbort) {
    sseAbort.abort();
    sseAbort = null;
  }
}

chrome.runtime.onConnect.addListener((port) => {
  if (port.name !== "streamseeker:events") return;
  subscribers.add(port);
  port.onDisconnect.addListener(() => {
    subscribers.delete(port);
    stopSseIfIdle();
  });
  ensureSseRunning();
});
