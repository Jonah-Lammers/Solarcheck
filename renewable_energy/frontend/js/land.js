/**
 * SolarCheck — Freiflächen-PV Suitability Logic
 *
 * Sends lat, lng, radius_km to the FastAPI backend and renders results.
 * No frameworks, no build step.
 */

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------
const API_BASE = "";

// ---------------------------------------------------------------------------
// DOM refs
// ---------------------------------------------------------------------------
const form        = document.getElementById("land-form");
const btnAnalyze  = document.getElementById("analyze-btn");
const resultsCard = document.getElementById("results");
const errorBanner = document.getElementById("error");

// ---------------------------------------------------------------------------
// Map state (Leaflet)
// ---------------------------------------------------------------------------
let map          = null;
let searchCircle = null;
let parcelsLayer = null;

const rHeading  = document.getElementById("r-heading");
const rArea     = document.getElementById("r-area");
const rAreaHa   = document.getElementById("r-area-ha");
const rPct      = document.getElementById("r-pct");
const rParcels  = document.getElementById("r-parcels");
const rScore    = document.getElementById("r-score");
const rRating   = document.getElementById("r-rating");
const factorsList = document.getElementById("factors-list");

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function fmt(n, decimals = 0) {
  return Number(n).toLocaleString("de-DE", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.remove("hidden");
}

function resetUI() {
  resultsCard.classList.add("hidden");
  errorBanner.classList.add("hidden");
}

/** Return CSS class for a factor score. Exclusions (score -1) get their own class. */
function scoreClass(score) {
  if (score < 0) return "exclusion";
  if (score >= 0.75) return "high";
  if (score >= 0.50) return "medium";
  return "low";
}

// ---------------------------------------------------------------------------
// Nominatim geocoding
// ---------------------------------------------------------------------------
const NOMINATIM_URL = "https://nominatim.openstreetmap.org/search";

/**
 * Geocode an address string via the Nominatim API.
 * Returns { lat, lng, displayName } or null if nothing was found.
 */
async function geocode(query) {
  const url = NOMINATIM_URL +
    "?q=" + encodeURIComponent(query) +
    "&format=json&limit=1&addressdetails=0";

  const res = await fetch(url, {
    headers: { "User-Agent": "SolarCheck-MVP/1.0" },
  });

  if (!res.ok) return null;

  const results = await res.json();
  if (!results || results.length === 0) return null;

  return {
    lat:         parseFloat(results[0].lat),
    lng:         parseFloat(results[0].lon),
    displayName: results[0].display_name,
  };
}

// ---------------------------------------------------------------------------
// Resolved-location element
// ---------------------------------------------------------------------------
const rLocation = document.getElementById("r-location");

/** Store the resolved name so renderResults can show it. */
let resolvedName = "";

/** Store the latest analysis context so the lead modal can include it. */
let currentAnalysis = null; // { lat, lng, score }

// ---------------------------------------------------------------------------
// Form submit
// ---------------------------------------------------------------------------
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  resetUI();

  const addressRaw = document.getElementById("address").value.trim();
  const radiusRaw  = document.getElementById("radius").value.trim();

  if (!addressRaw) {
    showError("Please enter an address or location.");
    return;
  }

  let radiusKm = null;
  if (radiusRaw !== "") {
    const r = parseFloat(radiusRaw);
    if (isNaN(r) || r <= 0 || r > 50) {
      showError("Radius must be between 1 and 50 km.");
      return;
    }
    radiusKm = r;
  }

  btnAnalyze.disabled    = true;
  btnAnalyze.textContent = "Locating\u2026";

  // ── Step 1: Geocode the address ────────────────────────────
  let geo;
  try {
    geo = await geocode(addressRaw);
  } catch (err) {
    showError("Geocoding failed \u2014 could not reach Nominatim. Check your internet connection.");
    btnAnalyze.disabled    = false;
    btnAnalyze.textContent = "Analyse Fl\u00e4che";
    return;
  }

  if (!geo) {
    showError("Location not found. Try a more specific address or place name.");
    btnAnalyze.disabled    = false;
    btnAnalyze.textContent = "Analyse Fl\u00e4che";
    return;
  }

  resolvedName = geo.displayName;

  // ── Step 2: Call the backend with resolved coordinates ─────
  btnAnalyze.textContent = "Analysing\u2026";

  const payload = { lat: geo.lat, lng: geo.lng };
  if (radiusKm !== null) payload.radius_km = radiusKm;

  try {
    const res = await fetch(`${API_BASE}/api/analysis/suitability`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      showError(errBody?.detail || `Server error (${res.status})`);
      return;
    }

    const data = await res.json();
    renderResults(data);

  } catch (err) {
    showError(
      "Could not reach the server. Make sure the backend is running."
    );
  } finally {
    btnAnalyze.disabled    = false;
    btnAnalyze.textContent = "Analyse Fl\u00e4che";
  }
});

// ---------------------------------------------------------------------------
// Lead capture modal
// ---------------------------------------------------------------------------
(function () {
  var overlay      = document.getElementById("lead-modal");
  var openBtn      = document.getElementById("cta-open-btn");
  var closeBtn     = document.getElementById("modal-close");
  var formWrap     = document.getElementById("modal-form-wrap");
  var leadForm     = document.getElementById("lead-form");
  var successEl    = document.getElementById("modal-success");
  var locationInfo = document.getElementById("modal-location-info");
  var formError    = document.getElementById("modal-form-error");

  function openModal() {
    resetModal();

    // Pre-fill location context above the form
    if (locationInfo) {
      var label = resolvedName ||
        (currentAnalysis
          ? fmt(currentAnalysis.lat, 4) + "\u00b0N, " + fmt(currentAnalysis.lng, 4) + "\u00b0E"
          : "");
      if (label) {
        locationInfo.textContent = "Site: " + label;
        locationInfo.classList.remove("hidden");
      }
    }

    overlay.classList.remove("hidden");
    document.body.style.overflow = "hidden";
    setTimeout(function () {
      var first = overlay.querySelector("input");
      if (first) first.focus();
    }, 50);
  }

  function closeModal() {
    overlay.classList.add("hidden");
    document.body.style.overflow = "";
  }

  function resetModal() {
    leadForm.reset();
    formWrap.classList.remove("hidden");
    successEl.classList.add("hidden");
    if (locationInfo) locationInfo.classList.add("hidden");
    if (formError)    formError.classList.add("hidden");
  }

  function showError(msg) {
    if (formError) {
      formError.textContent = msg;
      formError.classList.remove("hidden");
    }
  }

  openBtn.addEventListener("click", openModal);
  closeBtn.addEventListener("click", closeModal);

  overlay.addEventListener("click", function (e) {
    if (e.target === overlay) closeModal();
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !overlay.classList.contains("hidden")) closeModal();
  });

  leadForm.addEventListener("submit", async function (e) {
    e.preventDefault();
    if (formError) formError.classList.add("hidden");

    var name  = document.getElementById("lead-name").value.trim();
    var email = document.getElementById("lead-email").value.trim();
    var msg   = document.getElementById("lead-msg").value.trim();

    // Validate required fields
    if (!name) {
      showError("Please enter your name.");
      document.getElementById("lead-name").focus();
      return;
    }
    if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      showError("Please enter a valid email address.");
      document.getElementById("lead-email").focus();
      return;
    }

    var analysis = currentAnalysis || {};
    var locLabel = resolvedName ||
      (analysis.lat != null
        ? fmt(analysis.lat, 4) + "\u00b0N, " + fmt(analysis.lng, 4) + "\u00b0E"
        : "");

    var payload = {
      name:          name,
      email:         email,
      interest_type: "solar_farm",
      message:       msg       || undefined,
      lat:           analysis.lat   != null ? analysis.lat   : undefined,
      lng:           analysis.lng   != null ? analysis.lng   : undefined,
      score:         analysis.score != null ? analysis.score : undefined,
      address:       locLabel  || undefined,
    };

    var submitBtn = leadForm.querySelector("button[type='submit']");
    submitBtn.disabled    = true;
    submitBtn.textContent = "Sending\u2026";

    try {
      var res = await fetch("/api/leads/submit", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify(payload),
      });

      if (res.ok) {
        formWrap.classList.add("hidden");
        successEl.classList.remove("hidden");
        setTimeout(closeModal, 3000);
      } else {
        var body = await res.json().catch(function () { return null; });
        showError((body && body.detail) || "Something went wrong. Please try again.");
      }
    } catch (_err) {
      showError("Could not reach the server. Please check your connection.");
    } finally {
      submitBtn.disabled    = false;
      submitBtn.textContent = "Send request";
    }
  });
}());

// ---------------------------------------------------------------------------
// Default map — Germany overview, shown before the first analysis runs
// ---------------------------------------------------------------------------
document.addEventListener("DOMContentLoaded", function () {
  map = L.map("map", { zoomControl: true }).setView([51.1657, 10.4515], 6);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution:
      '&copy; <a href="https://openstreetmap.org/copyright">OpenStreetMap</a>',
    maxZoom: 18,
  }).addTo(map);
});

// ---------------------------------------------------------------------------
// Render results
// ---------------------------------------------------------------------------
function renderResults(data) {
  // Resolved location line (above heading)
  if (resolvedName) {
    rLocation.textContent = resolvedName;
    rLocation.classList.remove("hidden");
  } else {
    rLocation.classList.add("hidden");
  }

  // Compact coordinate + radius line for sidebar
  rHeading.textContent =
    `${fmt(data.radius_km, 1)}\u00a0km\u2002\u00b7\u2002` +
    `${fmt(data.lat, 4)}\u00b0\u202fN\u2002${fmt(data.lng, 4)}\u00b0\u202fE`;

  // Summary tiles
  rArea.textContent    = fmt(data.suitable_area_km2, 2);
  rAreaHa.textContent  = fmt(data.suitable_area_ha, 1);
  rPct.textContent     = fmt(data.usable_land_pct, 1) + " %";
  rParcels.textContent = data.n_parcels;
  rScore.textContent   = fmt(data.overall_score, 2);

  // Store context for the lead modal
  currentAnalysis = { lat: data.lat, lng: data.lng, score: data.overall_score };

  // Dynamic CTA headline based on score
  var ctaHeadline = document.getElementById("cta-headline");
  if (ctaHeadline) {
    if (data.overall_score >= 0.75) {
      ctaHeadline.textContent = "Strong solar potential detected";
    } else if (data.overall_score >= 0.50) {
      ctaHeadline.textContent = "Promising site for solar development";
    } else {
      ctaHeadline.textContent = "Limited suitability, but still worth reviewing";
    }
  }

  // Rating badge
  rRating.textContent = data.rating;
  rRating.className   = "suitability-badge " + data.rating;

  // Factor breakdown — exclusions (score -1) rendered differently from scoring factors
  factorsList.innerHTML = "";
  for (const f of data.factors) {
    const li = document.createElement("li");
    li.className = "factor-row";

    const isExclusion = f.score < 0;
    const cls = scoreClass(f.score);

    if (isExclusion) {
      // Exclusion factor: no bar, show "Exclusion" badge
      li.innerHTML =
        `<div class="factor-header">` +
          `<span class="factor-name">${esc(f.name)}</span>` +
          `<span class="suitability-badge exclusion">Exclusion</span>` +
        `</div>` +
        `<p class="factor-comment">${esc(f.comment)}</p>`;
    } else {
      // Scoring factor: show score badge + bar
      li.innerHTML =
        `<div class="factor-header">` +
          `<span class="factor-name">${esc(f.name)}</span>` +
          `<span class="suitability-badge ${cls}">${fmt(f.score, 2)}</span>` +
        `</div>` +
        `<div class="factor-bar-track">` +
          `<div class="factor-bar factor-bar--${cls}" style="width:${f.score * 100}%"></div>` +
        `</div>` +
        `<p class="factor-comment">${esc(f.comment)}</p>`;
    }

    factorsList.appendChild(li);
  }

  resultsCard.classList.remove("hidden");

  // Render the Leaflet map *after* the container is visible
  // (Leaflet needs a non-zero container size to initialise correctly).
  renderMap(data);
}

/** Minimal HTML escape. */
function esc(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

// ---------------------------------------------------------------------------
// Top Parcels side panel
// ---------------------------------------------------------------------------

/**
 * Build (or rebuild) the ranked list in #top-parcels-panel.
 *
 * Each entry in `entries` is a plain object:
 *   { layer: <Leaflet layer>, score: Number, area_ha: Number, listEl: null }
 *
 * After the DOM is built we write `item.listEl = li` back into each entry so
 * that the map's own mouseover/mouseout handlers (closures over the same
 * objects) can reach the list element without any extra lookup.
 */
function renderTopParcelsList(entries) {
  var panel = document.getElementById("top-parcels-panel");
  if (!panel) return;

  if (!entries || entries.length === 0) {
    panel.classList.add("hidden");
    return;
  }

  // Rank 1 = highest score.
  var ranked = entries.slice().sort(function (a, b) { return b.score - a.score; });

  var ul = panel.querySelector(".parcel-items");
  ul.innerHTML = "";

  ranked.forEach(function (item, idx) {
    var rank  = idx + 1;
    var isTop = rank === 1;
    var scoreColor = item.score >= 0.80 ? "var(--color-high)"
                   : item.score >= 0.65 ? "var(--color-medium)"
                   :                      "var(--color-low)";

    var li = document.createElement("li");
    li.className = "parcel-item" + (isTop ? " parcel-item--top" : "");
    li.innerHTML =
      '<span class="parcel-rank">' + rank + '</span>' +
      '<div class="parcel-details">' +
        '<span class="parcel-score" style="color:' + scoreColor + '">' +
          fmt(item.score, 2) +
        '</span>' +
        '<span class="parcel-area">' + fmt(item.area_ha, 1) + '\u00a0ha</span>' +
      '</div>' +
      (isTop ? '<span class="parcel-top-star" aria-hidden="true">\u2605</span>' : '');

    // Write the DOM reference back so the map's hover closure can use it.
    item.listEl = li;

    // ── List → map: click ──────────────────────────────────────
    li.addEventListener("click", function () {
      ul.querySelectorAll(".parcel-item").forEach(function (el) {
        el.classList.remove("active");
      });
      li.classList.add("active");
      map.fitBounds(item.layer.getBounds(), { padding: [40, 40] });
      item.layer.openPopup();
    });

    // ── List → map: hover ──────────────────────────────────────
    li.addEventListener("mouseenter", function () {
      item.layer.setStyle({ fillOpacity: 0.75, weight: 4.5, color: "#1e293b" });
      item.layer.bringToFront();
    });
    li.addEventListener("mouseleave", function () {
      parcelsLayer.resetStyle(item.layer);
    });

    ul.appendChild(li);
  });

  panel.classList.remove("hidden");
}

// ---------------------------------------------------------------------------
// Leaflet map
// ---------------------------------------------------------------------------

/** CORINE level-3 code → human-readable label. */
var LANDUSE_LABELS = {
  "211": "Arable land",
  "231": "Pasture / grassland",
  "321": "Natural grassland",
  "333": "Sparse vegetation",
  "131": "Mineral extraction site",
  "132": "Dump site",
  "133": "Construction site",
  "142": "Sport / leisure facility",
};

function landuseLabel(code) {
  if (code == null) return "\u2014";
  return LANDUSE_LABELS[String(code)] || "Class " + code;
}

/** Pick a fill colour from the parcel's score. */
function parcelColor(score) {
  if (score >= 0.80) return "#16a34a";   // high   — green
  if (score >= 0.65) return "#ca8a04";   // medium — amber
  return "#dc2626";                       // low    — red
}

/**
 * Determine the set of top-N parcel indices by score.
 * Returns a Set of feature indices (position in the features array).
 */
function topParcelIndices(geojson, n) {
  var features = geojson.features || [];
  // Build [{index, score}], sort descending, take first n
  var scored = features.map(function (f, i) {
    return { idx: i, score: f.properties.parcel_score || 0 };
  });
  scored.sort(function (a, b) { return b.score - a.score; });
  var topSet = new Set();
  for (var k = 0; k < Math.min(n, scored.length); k++) {
    topSet.add(scored[k].idx);
  }
  return topSet;
}

/**
 * (Re-)initialise the Leaflet map, draw the search-radius circle,
 * and render candidate parcels if GeoJSON is present.
 */
function renderMap(data) {
  // Tear down previous instance so the container is clean.
  if (map) {
    map.remove();
    map = null;
  }

  // Hide side panel until new parcel data is confirmed.
  var _panel = document.getElementById("top-parcels-panel");
  if (_panel) _panel.classList.add("hidden");

  // Give the map an initial centre + zoom so the tile layer starts
  // fetching immediately.  fitBounds() refines this after reflow.
  map = L.map("map").setView([data.lat, data.lng], 11);

  // ── Base tiles (OSM — no API key needed) ────────────────────
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution:
      '&copy; <a href="https://openstreetmap.org/copyright">OpenStreetMap</a>',
    maxZoom: 18,
  }).addTo(map);

  // ── Search-radius circle ────────────────────────────────────
  searchCircle = L.circle([data.lat, data.lng], {
    radius:      data.radius_km * 1000,
    color:       "#0d9488",
    fillColor:   "#0d9488",
    fillOpacity: 0.04,
    weight:      2,
    dashArray:   "6 4",
  }).addTo(map);

  // ── Candidate parcels ───────────────────────────────────────
  if (data.parcels_geojson) {
    // Pre-tag the top 5 parcels by score so both style() and
    // onEachFeature() can read the flag (Leaflet calls style first).
    var topSet = topParcelIndices(data.parcels_geojson, 5);
    (data.parcels_geojson.features || []).forEach(function (f, i) {
      f.properties._top5 = topSet.has(i);
    });

    // Will be populated in onEachFeature; passed to renderTopParcelsList after.
    var topLayers = [];

    parcelsLayer = L.geoJSON(data.parcels_geojson, {
      style: function (feature) {
        var score = feature.properties.parcel_score || 0;
        var c     = parcelColor(score);
        var isTop = feature.properties._top5;
        return {
          color:       isTop ? "#1e293b" : c,
          fillColor:   c,
          fillOpacity: isTop ? 0.50 : 0.30,
          weight:      isTop ? 3.5  : 1.5,
          opacity:     0.85,
        };
      },
      onEachFeature: function (feature, layer) {
        var p     = feature.properties;
        var score = p.parcel_score != null ? fmt(p.parcel_score, 2) : "\u2014";
        var area  = p.area_ha     != null ? fmt(p.area_ha, 1) + " ha" : "\u2014";
        var use   = landuseLabel(p.landuse_code);

        var rank = p._top5
          ? '<span style="color:#16a34a;font-weight:700">&#9733; Top parcel</span><br>'
          : "";

        layer.bindPopup(
          rank +
          "<strong>Parcel Score:</strong> " + score + "<br>" +
          "<strong>Area:</strong> " + area + "<br>" +
          "<strong>Land Use:</strong> " + esc(use)
        );

        // For top-5 parcels, build an entry shared with the side panel.
        // listEl starts null; renderTopParcelsList fills it in after the DOM
        // is built, so the map's hover closure can reach the list item.
        var entry = null;
        if (p._top5) {
          entry = { layer: layer, score: p.parcel_score || 0, area_ha: p.area_ha || 0, listEl: null };
          topLayers.push(entry);
        }

        // ── Map → list: hover ──────────────────────────────────
        layer.on("mouseover", function () {
          layer.setStyle({ fillOpacity: p._top5 ? 0.65 : 0.50 });
          if (entry && entry.listEl) entry.listEl.classList.add("hover");
        });
        layer.on("mouseout", function () {
          parcelsLayer.resetStyle(layer);
          if (entry && entry.listEl) entry.listEl.classList.remove("hover");
        });
      },
    }).addTo(map);

    // Build the ranked side panel now that all layer references exist.
    renderTopParcelsList(topLayers);
  }

  // ── Centre pin ──────────────────────────────────────────────
  L.circleMarker([data.lat, data.lng], {
    radius:      5,
    color:       "#0d9488",
    fillColor:   "#0d9488",
    fillOpacity: 1,
    weight:      2,
  })
    .bindTooltip("Search centre", { direction: "top", offset: [0, -6] })
    .addTo(map);

  // ── Fit view to search circle ──────────────────────────────
  // Defer the size check to the next frame — the results card has just
  // become visible (hidden class removed) but the browser hasn't reflowed
  // yet, so Leaflet still sees a 0×0 container and renders grey tiles.
  setTimeout(function () {
    map.invalidateSize();
    map.fitBounds(searchCircle.getBounds(), { padding: [30, 30] });
  }, 0);

  // ── Legend ──────────────────────────────────────────────────
  var legend = L.control({ position: "bottomright" });
  legend.onAdd = function () {
    var div = L.DomUtil.create("div", "map-legend");
    div.innerHTML = [
      "<strong>Suitability</strong>",
      '<i style="background:#16a34a"></i> High (&ge; 0.80)',
      '<i style="background:#ca8a04"></i> Medium (&ge; 0.65)',
      '<i style="background:#dc2626"></i> Low (&lt; 0.65)',
      '<i style="background:#0d9488;border-style:dashed"></i> Search area',
      '<span style="display:inline-block;width:14px;height:14px;' +
        'border:2.5px solid #1e293b;border-radius:3px;' +
        'margin-right:6px;vertical-align:middle"></span> Top 5',
    ].join("<br>");
    return div;
  };
  legend.addTo(map);
}
