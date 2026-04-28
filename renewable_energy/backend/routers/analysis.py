"""
Router: Freiflächen-PV Suitability Analysis
Prefix: /api/analysis

Analyses ground-mounted solar (utility-scale PV) suitability
for a circular area around a given coordinate.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from services.analysis_service import analyze_pv_suitability

router = APIRouter(prefix="/api/analysis", tags=["pv-suitability"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class PVAnalysisRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90, description="Latitude (WGS84)")
    lng: float = Field(..., ge=-180, le=180, description="Longitude (WGS84)")
    radius_km: float = Field(
        default=5.0, gt=0, le=50,
        description="Search radius in km (default 5, max 50)",
    )


class SuitabilityFactor(BaseModel):
    name: str
    score: float                        # 0.0–1.0 for scoring, -1 for exclusions
    comment: str


class PVAnalysisResponse(BaseModel):
    lat: float
    lng: float
    radius_km: float
    search_area_km2: float
    suitable_area_km2: float
    suitable_area_ha: float
    usable_land_pct: float              # 0 – 100
    n_parcels: int
    overall_score: float                # 0.0 – 1.0
    rating: str                         # "high" | "medium" | "low"
    factors: list[SuitabilityFactor]
    parcels_geojson: dict | None = None # GeoJSON FeatureCollection for map


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/suitability", response_model=PVAnalysisResponse)
def suitability(req: PVAnalysisRequest):
    """
    Analyse Freiflächen-PV suitability for a circular area.

    Phase 1 (current): hard exclusions (land use, protected areas,
    minimum parcel size) + placeholder scores for raster-based factors.

    Phase 2 (future): real raster scoring for solar irradiation,
    slope, and aspect via rasterstats.
    """
    return analyze_pv_suitability(
        lat=req.lat,
        lng=req.lng,
        radius_km=req.radius_km,
    )
