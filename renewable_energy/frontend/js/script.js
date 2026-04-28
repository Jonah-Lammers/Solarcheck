/**
 * SolarCheck — Frontend Logic
 *
 * Sends the form data to the FastAPI backend and renders the results.
 * No frameworks, no build step.
 */

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------
const API_BASE = "http://localhost:8000";   // change when deploying

// ---------------------------------------------------------------------------
// DOM refs
// ---------------------------------------------------------------------------
const form        = document.getElementById("solar-form");
const btnAnalyze  = document.getElementById("analyze-btn");
const resultsCard = document.getElementById("results");
const errorBanner = document.getElementById("error");

const rEnergy      = document.getElementById("r-energy");
const rSavings     = document.getElementById("r-savings");
const rCo2         = document.getElementById("r-co2");
const rPanels      = document.getElementById("r-panels");
const rSuitability = document.getElementById("r-suitability");
const rDetail      = document.getElementById("r-detail");

// Lead-generation DOM refs
const ctaWrapper   = document.getElementById("cta-wrapper");
const ctaBtn       = document.getElementById("cta-btn");
const leadSection  = document.getElementById("lead-section");
const leadForm     = document.getElementById("lead-form");
const leadSubmit   = document.getElementById("lead-submit-btn");
const leadSuccess  = document.getElementById("lead-success");
const leadSuccessMsg = document.getElementById("lead-success-msg");

// Stores the address from the last solar analysis so we can pass it to the lead
let lastSolarAddress = "";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Format a number with locale-aware thousands separators. */
function fmt(n, decimals = 0) {
  return Number(n).toLocaleString("de-DE", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** Show the error banner with a message. */
function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.remove("hidden");
}

/** Hide results, error, and lead form when starting a new analysis. */
function resetUI() {
  resultsCard.classList.add("hidden");
  errorBanner.classList.add("hidden");
  // Reset lead flow so it's fresh for the next analysis
  ctaWrapper.classList.remove("hidden");
  leadSection.classList.add("hidden");
  leadSuccess.classList.add("hidden");
  if (leadForm) leadForm.reset();
}

// ---------------------------------------------------------------------------
// Main handler
// ---------------------------------------------------------------------------
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  resetUI();

  // ── Collect input ──────────────────────────────────────────
  const address  = document.getElementById("address").value.trim();
  const roofRaw  = document.getElementById("roof-area").value.trim();

  if (!address) {
    showError("Please enter an address.");
    return;
  }

  const payload = { address };
  if (roofRaw !== "") {
    const roofNum = parseFloat(roofRaw);
    if (isNaN(roofNum) || roofNum <= 0) {
      showError("Roof area must be a positive number.");
      return;
    }
    payload.roof_area_m2 = roofNum;
  }

  // ── Call API ───────────────────────────────────────────────
  btnAnalyze.disabled  = true;
  btnAnalyze.textContent = "Analyzing…";

  try {
    const res = await fetch(`${API_BASE}/api/solar/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errBody = await res.json().catch(() => null);
      const msg = errBody?.detail || `Server error (${res.status})`;
      showError(msg);
      return;
    }

    const data = await res.json();
    renderResults(data);

  } catch (err) {
    showError(
      "Could not reach the server. Make sure the backend is running on "
      + API_BASE
    );
  } finally {
    btnAnalyze.disabled  = false;
    btnAnalyze.textContent = "Analyze Solar Potential";
  }
});

// ---------------------------------------------------------------------------
// Render
// ---------------------------------------------------------------------------
function renderResults(data) {
  rEnergy.textContent  = fmt(data.energy_kwh_per_year);
  rSavings.textContent = fmt(data.savings_eur_per_year, 2);
  rCo2.textContent     = fmt(data.co2_saved_tons_per_year, 2);
  rPanels.textContent  = data.panel_count;

  // Suitability badge
  const s = data.suitability;                       // "high" | "medium" | "low"
  rSuitability.textContent = s;
  rSuitability.className   = "suitability-badge " + s;  // applies colour class

  // Detail line
  rDetail.textContent =
    `Based on ${fmt(data.usable_area_m2, 1)} m² usable roof area `
    + `(${fmt(data.roof_area_m2)} m² total) with ${data.panel_count} panels.`;

  // Remember address for the lead form
  lastSolarAddress = data.address;

  resultsCard.classList.remove("hidden");
}

// ---------------------------------------------------------------------------
// CTA → reveal lead form
// ---------------------------------------------------------------------------
ctaBtn.addEventListener("click", () => {
  ctaWrapper.classList.add("hidden");
  leadSection.classList.remove("hidden");
});

// ---------------------------------------------------------------------------
// Lead form submit
// ---------------------------------------------------------------------------
leadForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const name  = document.getElementById("lead-name").value.trim();
  const email = document.getElementById("lead-email").value.trim();
  const phone = document.getElementById("lead-phone").value.trim();

  if (!name || !email) {
    showError("Please fill in your name and email.");
    return;
  }

  const payload = {
    name,
    email,
    phone: phone || null,
    address: lastSolarAddress || null,
    interest_type: "solar_household",
  };

  leadSubmit.disabled    = true;
  leadSubmit.textContent = "Sending…";
  errorBanner.classList.add("hidden");

  try {
    const res = await fetch(`${API_BASE}/api/leads/submit`, {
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

    // Hide form, show success
    leadSection.classList.add("hidden");
    leadSuccessMsg.textContent = data.message;
    leadSuccess.classList.remove("hidden");

  } catch (err) {
    showError("Could not reach the server. Please try again.");
  } finally {
    leadSubmit.disabled    = false;
    leadSubmit.textContent = "Send My Request";
  }
});
