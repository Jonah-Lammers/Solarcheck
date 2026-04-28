"""
Router: Solar Potential Analysis
Prefix: /api/solar

Handles requests for household rooftop solar estimates.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from services.solar_service import estimate_solar_potential

router = APIRouter(prefix="/api/solar", tags=["solar"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class SolarRequest(BaseModel):
    address: str
    roof_area_m2: float | None = None  # optional — defaults to 80 m² in service


class SolarResponse(BaseModel):
    address: str
    roof_area_m2: float
    usable_area_m2: float
    panel_count: int
    energy_kwh_per_year: float
    savings_eur_per_year: float
    co2_saved_tons_per_year: float
    suitability: str  # "high", "medium", or "low"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/analyze", response_model=SolarResponse)
def analyze_solar(req: SolarRequest):
    """
    Accept an address (+ optional roof area), return estimated annual
    solar yield, financial savings, CO₂ impact, and a suitability rating.
    """
    result = estimate_solar_potential(req.address, req.roof_area_m2)
    return result
