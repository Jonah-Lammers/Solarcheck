"""
Renewable Energy Platform — MVP Entry Point
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from routers import solar, analysis, lead

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(
    title="Renewable Energy Platform",
    version="0.1.0",
    description="MVP: Solar analysis, land suitability, and lead generation",
)

# ---------------------------------------------------------------------------
# CORS — allow the frontend (served separately or from disk) to call the API
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this before going to production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers — each feature lives in its own module
# ---------------------------------------------------------------------------
app.include_router(solar.router)
app.include_router(analysis.router)
app.include_router(lead.router)


# ---------------------------------------------------------------------------
# Page routes — explicit FileResponse so the router wins over StaticFiles
# ---------------------------------------------------------------------------
@app.get("/")
def root():
    return FileResponse(FRONTEND_DIR / "solarcheck_werbung.html")


@app.get("/analysis")
def analysis_page():
    return FileResponse(FRONTEND_DIR / "land.html")


# ---------------------------------------------------------------------------
# Startup — log geo-data status so you know which mode you're running in
# ---------------------------------------------------------------------------
@app.on_event("startup")
def _log_geodata_status():
    from services.geo_data import geo
    if geo.has_vector_data:
        print(
            f"[GEO] Vector data loaded — "
            f"protected: {len(geo.protected)} features, "
            f"landuse: {len(geo.landuse)} features"
        )
        if geo.has_raster_data:
            print("[GEO] Raster data available — full scoring enabled")
        else:
            print("[GEO] Raster data missing — using placeholder scores for PVOUT/slope/aspect")
    else:
        print("[GEO] No vector data found — using placeholder calculations")


# ---------------------------------------------------------------------------
# Static files — serve the frontend from ../frontend
# Mount AFTER routers so /api/* routes take priority
# ---------------------------------------------------------------------------
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
