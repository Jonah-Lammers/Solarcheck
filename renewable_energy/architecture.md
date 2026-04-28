# Renewable Energy Platform — MVP Architecture

## Overview

A lightweight three-feature platform: solar potential analysis for households, land suitability analysis for wind/solar farms, and lead generation connecting users with energy companies.

---

## Project Structure

```
renewable-energy-platform/
├── backend/
│   ├── main.py                  # FastAPI app entry point, CORS config
│   ├── routers/
│   │   ├── solar.py             # /api/solar — household solar analysis
│   │   ├── land.py              # /api/land — wind/solar farm suitability
│   │   └── leads.py             # /api/leads — offer request form
│   ├── services/
│   │   ├── solar_analysis.py    # GeoPandas logic for rooftop solar
│   │   ├── land_analysis.py     # GeoPandas logic for land suitability
│   │   └── lead_service.py      # Store lead, notify company (email)
│   ├── data/
│   │   ├── solar_irradiance.geojson
│   │   ├── land_use.geojson
│   │   └── protected_areas.geojson
│   └── requirements.txt
├── frontend/
│   ├── index.html               # Landing page with nav to three features
│   ├── solar.html               # Household solar analysis page
│   ├── land.html                # Land suitability analysis page
│   ├── leads.html               # Request-an-offer form
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── solar.js             # Fetch calls to /api/solar
│       ├── land.js              # Fetch calls to /api/land, map rendering
│       └── leads.js             # Form submission to /api/leads
└── README.md
```

---

## Frontend Structure

Four static HTML pages served by FastAPI's `StaticFiles` middleware. No build step, no framework.

| Page            | Purpose                                | Key UI Elements                          |
|-----------------|----------------------------------------|------------------------------------------|
| `index.html`    | Landing page                           | Brief intro, three feature cards         |
| `solar.html`    | Household solar potential              | Address input, results panel             |
| `land.html`     | Land suitability for farms             | Map (Leaflet.js), layer toggles, legend  |
| `leads.html`    | Request an offer from a company        | Contact form (name, email, address, type)|

**External libraries (CDN only):**
- Leaflet.js — interactive map on the land suitability page
- (Optional) Chart.js — bar chart for solar yield estimate

---

## Backend Structure

FastAPI with three routers, each backed by a thin service layer.

```
Request → Router (validation) → Service (business logic + GeoPandas) → Response
```

### Routers

| Router          | Endpoints                     | Input                          | Output                        |
|-----------------|-------------------------------|--------------------------------|-------------------------------|
| `solar.py`      | `POST /api/solar/analyze`     | `{ address, roof_area_m2 }`   | `{ kwh_year, panel_count, co2_saved_kg }` |
| `land.py`       | `POST /api/land/analyze`      | `{ lat, lng, radius_km }`     | `{ suitability_score, factors[], geojson_overlay }` |
| `leads.py`      | `POST /api/leads`             | `{ name, email, address, interest_type }` | `{ status: "received" }`   |

### Services

| Service                | What it does                                                    |
|------------------------|-----------------------------------------------------------------|
| `solar_analysis.py`    | Geocodes address → point-in-polygon lookup against irradiance data → calculates annual yield based on roof area and local irradiance |
| `land_analysis.py`     | Buffers the input point by radius → intersects with land use, slope, protected areas → scores suitability per cell → returns GeoJSON overlay |
| `lead_service.py`      | Validates input → writes lead to SQLite → sends notification email (or queues it) |

---

## Data Flow — Step by Step

### Feature 1: Solar Potential Analysis

```
User enters address + roof size
        │
        ▼
solar.js → POST /api/solar/analyze { address, roof_area_m2 }
        │
        ▼
solar router validates input
        │
        ▼
solar_analysis service:
  1. Geocode address → (lat, lng)   [Nominatim / simple lookup table]
  2. Load solar_irradiance.geojson into GeoDataFrame
  3. Point-in-polygon: find irradiance zone for (lat, lng)
  4. Calculate:  kwh_year = irradiance × roof_area × panel_efficiency
  5. Estimate:   panel_count = roof_area / 1.7m² per panel
  6. Estimate:   co2_saved  = kwh_year × 0.4 kg/kWh
        │
        ▼
JSON response → solar.js renders results panel
```

### Feature 2: Land Suitability Analysis

```
User clicks a point on the Leaflet map (or enters coordinates)
        │
        ▼
land.js → POST /api/land/analyze { lat, lng, radius_km }
        │
        ▼
land router validates input
        │
        ▼
land_analysis service:
  1. Create point geometry → buffer by radius_km
  2. Load land_use.geojson, protected_areas.geojson
  3. Clip layers to buffer zone
  4. Score each cell:
     - Land type (farmland=high, forest=low, urban=excluded)
     - Slope (flat=high, steep=low)
     - Protected area overlap (any=excluded)
  5. Build result GeoJSON with suitability scores per cell
        │
        ▼
JSON response with GeoJSON → land.js renders colored overlay on map
```

### Feature 3: Lead Generation

```
User fills out contact form
        │
        ▼
leads.js → POST /api/leads { name, email, address, interest_type }
        │
        ▼
leads router validates input (Pydantic model)
        │
        ▼
lead_service:
  1. Write lead record to SQLite  (table: leads)
  2. Send email notification to matched company  [smtplib, or log for MVP]
        │
        ▼
JSON response { status: "received" } → leads.js shows confirmation
```

---

## Where Geospatial Analysis Happens

All geospatial processing runs **server-side in the service layer** using GeoPandas.

```
┌──────────────┐       JSON        ┌──────────────────┐     GeoDataFrames     ┌─────────────────┐
│   Frontend   │  ───────────────► │  FastAPI Router   │  ──────────────────►  │  Service Layer  │
│  (Leaflet)   │  ◄─────────────── │  (validation)     │  ◄──────────────────  │  (GeoPandas)    │
└──────────────┘    JSON/GeoJSON   └──────────────────┘    results / GeoJSON   └─────────────────┘
                                                                                      │
                                                                               reads from disk
                                                                                      │
                                                                               ┌──────────────┐
                                                                               │  .geojson    │
                                                                               │  data files  │
                                                                               └──────────────┘
```

The frontend **never** runs geospatial logic. It only:
- Sends coordinates/addresses to the API
- Renders returned GeoJSON on a Leaflet map

---

## Database (MVP)

**SQLite** — single file, zero config, good enough for an MVP.

One table for now:

```sql
CREATE TABLE leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    address TEXT,
    interest_type TEXT CHECK(interest_type IN ('solar_household', 'solar_farm', 'wind_farm')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Geospatial data stays as flat `.geojson` files on disk — no PostGIS needed at this stage.

---

## Key MVP Decisions

| Decision                        | Rationale                                          |
|---------------------------------|----------------------------------------------------|
| Static HTML, no framework       | Fastest to ship; easy to replace later with React   |
| GeoPandas, not PostGIS          | Already partly implemented; avoids DB complexity    |
| GeoJSON files, not a database   | Small datasets for MVP; load into memory on startup |
| SQLite for leads only           | Only structured data that needs persistence         |
| Leaflet.js for maps             | Free, lightweight, well-documented                  |
| FastAPI serves frontend too     | One process to run; split later if needed           |

---

## What to Build First (Suggested Order)

1. **Project skeleton** — FastAPI app, static file serving, one working HTML page
2. **Lead generation form** — simplest feature, end-to-end POST → SQLite → confirmation
3. **Solar potential analysis** — address input → geocode → irradiance lookup → results
4. **Land suitability analysis** — map UI → coordinate selection → GeoPandas analysis → GeoJSON overlay
