"""
Router: Lead Generation
Prefix: /api/leads

Handles offer-request forms.  Leads are persisted to a CSV file so they can
be inspected without a database.
"""

import csv
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/api/leads", tags=["leads"])

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
LEADS_CSV = Path(__file__).resolve().parent.parent / "data" / "leads.csv"

CSV_FIELDS = [
    "timestamp", "name", "email", "message",
    "lat", "lng", "score", "interest_type", "address",
]

# Printed once at startup so the resolved path is visible in uvicorn output.
print(f"[LEAD] CSV storage: {LEADS_CSV}")


def _ensure_csv() -> None:
    """Create the file with a header row if it does not exist yet."""
    if not LEADS_CSV.exists():
        LEADS_CSV.parent.mkdir(parents=True, exist_ok=True)
        with LEADS_CSV.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            writer.writeheader()
        print(f"[LEAD] Created {LEADS_CSV}")


def _append_lead(row: dict) -> None:
    print("Saving lead to:", LEADS_CSV)
    try:
        _ensure_csv()
        with LEADS_CSV.open("a", newline="", encoding="utf-8") as fh:
            csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore").writerow(row)
        print(f"[LEAD] Row written — {LEADS_CSV.stat().st_size} bytes total")
    except Exception as exc:
        print(f"[LEAD] ERROR writing to CSV: {exc}")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class LeadRequest(BaseModel):
    name:          str
    email:         str
    interest_type: str
    # Optional fields kept for backwards compatibility
    phone:         str | None = None
    address:       str | None = None
    # Analysis context — sent by the analysis tool
    message:       str | None = None
    lat:           float | None = None
    lng:           float | None = None
    score:         float | None = None


class LeadResponse(BaseModel):
    status:  str
    message: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/submit", response_model=LeadResponse)
def submit_lead(req: LeadRequest) -> LeadResponse:
    """Accept a lead form submission and persist it to CSV."""
    row = {
        "timestamp":     datetime.now(timezone.utc).isoformat(),
        "name":          req.name,
        "email":         req.email,
        "message":       req.message or "",
        "lat":           "" if req.lat  is None else req.lat,
        "lng":           "" if req.lng  is None else req.lng,
        "score":         "" if req.score is None else req.score,
        "interest_type": req.interest_type,
        "address":       req.address or "",
    }
    _append_lead(row)
    print(f"[LEAD] {req.name} <{req.email}> — {req.interest_type}")

    return LeadResponse(
        status="received",
        message=f"Thanks {req.name}, your request has been submitted.",
    )


@router.get("", response_model=list[dict])
def list_leads() -> list[dict]:
    """Return all stored leads as a JSON list (newest last)."""
    if not LEADS_CSV.exists():
        return []
    with LEADS_CSV.open("r", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))
