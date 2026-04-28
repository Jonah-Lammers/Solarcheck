#!/usr/bin/env python3
"""
Download BfN Schutzgebiete via WFS and save as a single GeoPackage.

Usage
─────
    cd backend/
    pip install geopandas
    python scripts/download_protected_areas.py

What it does
────────────
1. Connects to the BfN WFS (OGC WFS 2.0.0) via GDAL's WFS driver
2. Discovers available layers via GetCapabilities
3. Downloads each protected-area category (handles namespaced layer names)
4. Merges them into a single GeoDataFrame with a unified schema:
       geometry | name | category
5. Reprojects to ETRS89-LAEA (EPSG:3035)
6. Saves to  data/vector/protected_areas.gpkg

GDAL's WFS driver handles GML/XML parsing and paging automatically —
no manual JSON or XML parsing required.

Data source
───────────
Bundesamt für Naturschutz (BfN)
WFS: https://geodienste.bfn.de/ogc/wfs/schutzgebiet
Licence: dl-de/by-2-0  (free to use with attribution)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import fiona
import geopandas as gpd
import pandas as pd

# ---------------------------------------------------------------------------
# GDAL WFS driver configuration (via environment variables)
# ---------------------------------------------------------------------------
# Enable automatic paging — GDAL fetches COUNT features per request and
# increments STARTINDEX until the server returns an empty page.
os.environ.setdefault("OGR_WFS_PAGING_ALLOWED", "YES")
os.environ.setdefault("OGR_WFS_PAGE_SIZE", "1000")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "120")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
WFS_BASE = "https://geodienste.bfn.de/ogc/wfs/schutzgebiet"
WFS_URL = f"WFS:{WFS_BASE}"

# Expected layer names → human-readable category label.
# The WFS may serve these with a namespace prefix
# (e.g. "schutzgebiet:Naturschutzgebiete").
LAYERS: dict[str, str] = {
    "Naturschutzgebiete":           "Naturschutzgebiet",
    "Nationalparke":                "Nationalpark",
    "Nationale_Naturmonumente":     "Nationales_Naturmonument",
    "Biosphaerenreservate":         "Biosphärenreservat",
    "Landschaftsschutzgebiete":     "Landschaftsschutzgebiet",
    "Fauna_Flora_Habitat_Gebiete":  "FFH-Gebiet",
    "Vogelschutzgebiete":           "Vogelschutzgebiet",
}

# Historical alternative names BfN has used for some layers.
ALTERNATIVE_NAMES: dict[str, list[str]] = {
    "Fauna_Flora_Habitat_Gebiete": ["FFH_Gebiete", "FFHGebiete"],
    "Vogelschutzgebiete":          ["SPA_Gebiete", "Vogelschutz"],
    "Biosphaerenreservate":        ["Biospharenreservate", "Biosphaerenreservat"],
    "Nationale_Naturmonumente":    ["NationaleNaturmonumente", "Nat_Naturmonumente"],
}

# Output
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "vector"
OUTPUT_FILE = OUTPUT_DIR / "protected_areas.gpkg"

TARGET_CRS = "EPSG:3035"


# ---------------------------------------------------------------------------
# WFS layer discovery
# ---------------------------------------------------------------------------
def _discover_layers() -> list[str]:
    """
    Send a GetCapabilities request via GDAL's WFS driver and return
    the list of available layer names (may include namespace prefixes).
    """
    try:
        return fiona.listlayers(WFS_URL)
    except Exception as exc:
        print(f"  ⚠️  GetCapabilities failed: {exc}")
        return []


def _match_layer(expected: str, available: list[str]) -> str | None:
    """
    Match an expected bare layer name against the WFS's advertised layers.

    Handles three forms:
      1.  Exact match           "Naturschutzgebiete"
      2.  Namespace prefix      "schutzgebiet:Naturschutzgebiete"
      3.  Historical rename     "FFH_Gebiete" → "Fauna_Flora_Habitat_Gebiete"
    """
    # 1. Exact match
    if expected in available:
        return expected

    # 2. Namespaced match  (split on ":" and compare the local part)
    for avail in available:
        bare = avail.split(":")[-1]
        if bare == expected:
            return avail

    # 3. Case-insensitive match
    for avail in available:
        bare = avail.split(":")[-1]
        if bare.lower() == expected.lower():
            return avail

    # 4. Known alternative / historical names
    for alt in ALTERNATIVE_NAMES.get(expected, []):
        for avail in available:
            bare = avail.split(":")[-1]
            if bare == alt or bare.lower() == alt.lower():
                return avail

    return None


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------
def _find_name_column(gdf: gpd.GeoDataFrame) -> str | None:
    """Find the most likely 'name' column in a BfN GeoDataFrame."""
    candidates = [
        "NAME", "name", "Name",
        "GEBIETSNAME", "Gebietsname", "gebietsname",
        "GEBIETSNAM",
        "BEZEICHNUNG", "bezeichnung",
    ]
    for c in candidates:
        if c in gdf.columns:
            return c
    # Fuzzy fallback — any column containing "name" or "bezeich"
    for c in gdf.columns:
        if "name" in c.lower() or "bezeich" in c.lower():
            return c
    return None


def _download_layer(
    wfs_layer_name: str,
    category: str,
) -> gpd.GeoDataFrame | None:
    """
    Download a single WFS layer via GDAL's WFS driver.

    GDAL handles GML/XML parsing and paging internally —
    this function just calls gpd.read_file() with the WFS URL.
    """
    try:
        gdf = gpd.read_file(WFS_URL, layer=wfs_layer_name)
    except Exception as exc:
        print(f"\n  ⚠️  Failed to read layer: {exc}")
        return None

    if gdf.empty:
        return None

    # Normalise to unified schema: geometry | name | category
    name_col = _find_name_column(gdf)

    result = gpd.GeoDataFrame(
        {
            "geometry": gdf.geometry,
            "name":     gdf[name_col] if name_col else "Unknown",
            "category": category,
        },
        crs=gdf.crs,
    )

    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("=" * 60)
    print("BfN Schutzgebiete → protected_areas.gpkg")
    print("=" * 60)
    print(f"WFS endpoint: {WFS_BASE}")
    print(f"Output:       {OUTPUT_FILE}")
    print()

    # ── 1. Discover available layers ─────────────────────────
    print("Discovering WFS layers (GetCapabilities) …")
    available = _discover_layers()

    if not available:
        print("\n❌  Could not discover WFS layers.")
        print("    Check your internet connection and the WFS URL.")
        sys.exit(1)

    print(f"  Found {len(available)} layers: {available}")
    print()

    # ── 2. Download each layer ───────────────────────────────
    frames: list[gpd.GeoDataFrame] = []

    for expected_name, category in LAYERS.items():
        matched = _match_layer(expected_name, available)

        if matched is None:
            print(f"  ⚠️  {expected_name} — not found in WFS, skipping")
            continue

        print(f"  ⏳  {matched} …", end="", flush=True)
        gdf = _download_layer(matched, category)

        if gdf is not None and not gdf.empty:
            print(f"  ✓  ({len(gdf)} features)")
            frames.append(gdf)
        else:
            print("  ⚠️  no features returned")

    if not frames:
        print("\n❌  No data downloaded.  Check internet connection and WFS URL.")
        sys.exit(1)

    # ── 3. Merge ─────────────────────────────────────────────
    print(f"\nMerging {len(frames)} layers …")
    merged = pd.concat(frames, ignore_index=True)
    merged = gpd.GeoDataFrame(merged, geometry="geometry")

    # Ensure CRS is set (BfN typically serves EPSG:4326 or EPSG:25832)
    if merged.crs is None:
        merged = merged.set_crs("EPSG:4326")

    # ── 4. Reproject ─────────────────────────────────────────
    if merged.crs.to_epsg() != 3035:
        print(f"Reprojecting {merged.crs} → {TARGET_CRS} …")
        merged = merged.to_crs(TARGET_CRS)

    # ── 5. Save ──────────────────────────────────────────────
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    merged.to_file(OUTPUT_FILE, driver="GPKG")

    print()
    print("=" * 60)
    print(f"✅  Saved {len(merged)} features to {OUTPUT_FILE}")
    print(f"    Categories: {sorted(merged['category'].unique())}")
    print(f"    CRS: {merged.crs}")
    print(f"    File size: {OUTPUT_FILE.stat().st_size / 1024 / 1024:.1f} MB")
    print("=" * 60)


if __name__ == "__main__":
    main()
