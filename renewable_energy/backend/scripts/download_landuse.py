#!/usr/bin/env python3
"""
Download CORINE Land Cover 2018 (Germany) and save as landuse.gpkg.

Usage
─────
    cd backend/
    pip install geopandas requests

    # Option A — automated download from EEA Discomap (no login needed)
    python scripts/download_landuse.py

    # Option B — from a file you already downloaded from Copernicus
    python scripts/download_landuse.py --source ~/Downloads/U2018_CLC2018_V2020_20u1.gpkg

What it does
────────────
1. Downloads CLC2018 vector features for Germany from the EEA Discomap
   ArcGIS REST service (spatial filter on Germany's bounding box), OR
   loads a local file supplied via --source.
2. Keeps only:  geometry + CODE_18
3. Renames CODE_18 → class_code  (what geo_data.py expects)
4. Ensures CRS is EPSG:3035 (ETRS89-LAEA, metric)
5. Saves to  data/vector/landuse.gpkg

If the automated download fails the script prints instructions for
manual download from the Copernicus portal and exits.

Data source
───────────
CORINE Land Cover 2018, version 2020_20u1
European Environment Agency / Copernicus Land Monitoring Service
Licence: Copernicus (free to use with attribution)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import geopandas as gpd
import requests
from shapely.geometry import box

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "vector"
OUTPUT_FILE = OUTPUT_DIR / "landuse.gpkg"
TARGET_CRS = "EPSG:3035"

# Germany bounding box — with a small buffer so border areas aren't clipped.
DE_BBOX_WGS84 = (5.8, 47.2, 15.1, 55.1)       # xmin, ymin, xmax, ymax
DE_BBOX_3035  = (4020000, 2680000, 4680000, 3560000)

# EEA Discomap ArcGIS REST endpoint for CLC2018.
# Layer 0 = CLC2018 polygons.  No authentication required.
DISCOMAP_URL = (
    "https://image.discomap.eea.europa.eu/arcgis/rest/services"
    "/Corine/CLC2018_WM/MapServer/0/query"
)
PAGE_SIZE = 2_000

# Known column-name variations across CLC2018 distributions.
CODE_COLUMNS = [
    "CODE_18", "Code_18", "code_18",
    "CLC_CODE", "clc_code",
    "CODE18", "code18",
]

# Copernicus portal — for manual-download instructions.
COPERNICUS_URL = (
    "https://land.copernicus.eu/en/products/corine-land-cover/clc2018"
)

# CORINE level-3 codes the pipeline treats as suitable for ground-mounted PV.
# Duplicated from geo_data.py so the script stays self-contained.
SUITABLE_CODES: set[str] = {
    "211", "231", "321", "333", "131", "132", "133", "142",
}


# ---------------------------------------------------------------------------
# Download via EEA Discomap (ArcGIS REST API)
# ---------------------------------------------------------------------------
def _download_from_discomap() -> gpd.GeoDataFrame | None:
    """
    Page through CLC2018 features for Germany from the EEA Discomap
    ArcGIS REST service.  Returns a GeoDataFrame, or None on failure.
    """
    xmin, ymin, xmax, ymax = DE_BBOX_WGS84
    all_features: list[dict] = []
    offset = 0

    print(f"  Endpoint: {DISCOMAP_URL}")
    print(f"  BBOX (WGS84): {DE_BBOX_WGS84}")
    print(f"  ⏳  Downloading", end="", flush=True)

    while True:
        params = {
            "where":              "1=1",
            "geometry":           f"{xmin},{ymin},{xmax},{ymax}",
            "geometryType":       "esriGeometryEnvelope",
            "inSR":               "4326",
            "outSR":              "4326",
            "outFields":          "CODE_18",
            "returnGeometry":     "true",
            "resultOffset":       offset,
            "resultRecordCount":  PAGE_SIZE,
            "f":                  "geojson",
        }

        try:
            resp = requests.get(DISCOMAP_URL, params=params, timeout=120)
            resp.raise_for_status()
        except requests.RequestException as exc:
            if offset == 0:
                print(f"\n  ⚠️  Download failed: {exc}")
                return None
            print(f"\n  ⚠️  Error at offset {offset}: {exc}")
            break

        data = resp.json()

        # ArcGIS-style error envelope
        if "error" in data:
            msg = data["error"].get("message", "Unknown error")
            if offset == 0:
                print(f"\n  ⚠️  API error: {msg}")
                return None
            break

        features = data.get("features", [])
        if not features:
            break

        all_features.extend(features)
        print(f" {len(all_features)}", end="", flush=True)

        if len(features) < PAGE_SIZE:
            break  # last page

        offset += PAGE_SIZE
        time.sleep(0.3)  # polite pacing

    if not all_features:
        print("\n  ⚠️  No features returned")
        return None

    print(f"  ✓  ({len(all_features)} features)")

    geojson = {"type": "FeatureCollection", "features": all_features}
    gdf = gpd.GeoDataFrame.from_features(geojson, crs="EPSG:4326")
    return gdf


# ---------------------------------------------------------------------------
# Load from a local file
# ---------------------------------------------------------------------------
def _load_from_source(source_path: str) -> gpd.GeoDataFrame:
    """Load a CLC file from disk (GeoPackage, Shapefile, GeoJSON, or .zip)."""
    path = Path(source_path).expanduser().resolve()
    if not path.exists():
        print(f"❌  File not found: {path}")
        sys.exit(1)

    print(f"  Loading {path.name} …")
    gdf = gpd.read_file(path)
    print(f"  ✓  {len(gdf):,} features, CRS: {gdf.crs}")
    return gdf


# ---------------------------------------------------------------------------
# Processing helpers
# ---------------------------------------------------------------------------
def _find_code_column(gdf: gpd.GeoDataFrame) -> str | None:
    """Find the CLC code column by trying known name variants."""
    for candidate in CODE_COLUMNS:
        if candidate in gdf.columns:
            return candidate
    # Case-insensitive fallback
    lower_map = {c.lower(): c for c in gdf.columns}
    for candidate in CODE_COLUMNS:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def _clip_to_germany(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Clip a (possibly European) dataset to Germany's bounding box."""
    # Reproject to metric CRS first so the BBOX comparison is accurate.
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    if gdf.crs.to_epsg() != 3035:
        print(f"  Reprojecting {gdf.crs} → {TARGET_CRS} …")
        gdf = gdf.to_crs(TARGET_CRS)

    de_box = box(*DE_BBOX_3035)
    n_before = len(gdf)

    print("  Clipping to Germany BBOX …")
    gdf = gdf[gdf.intersects(de_box)].copy()
    gdf = gpd.clip(gdf, de_box)

    print(f"  ✓  {n_before:,} → {len(gdf):,} features")
    return gdf


def _process(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Keep geometry + code column, rename, ensure CRS."""
    code_col = _find_code_column(gdf)
    if code_col is None:
        print(f"❌  Could not find CLC code column.")
        print(f"    Available columns: {list(gdf.columns)}")
        print(f"    Expected one of:   {CODE_COLUMNS}")
        sys.exit(1)

    print(f"  Code column found: {code_col}")

    result = gdf[["geometry", code_col]].copy()
    result = result.rename(columns={code_col: "class_code"})
    result["class_code"] = result["class_code"].astype(str)

    # Ensure EPSG:3035
    if result.crs is None:
        result = result.set_crs("EPSG:4326")
    if result.crs.to_epsg() != 3035:
        print(f"  Reprojecting to {TARGET_CRS} …")
        result = result.to_crs(TARGET_CRS)

    # Drop empty / null geometries
    n_before = len(result)
    result = result[~result.geometry.is_empty & result.geometry.notna()]
    n_dropped = n_before - len(result)
    if n_dropped:
        print(f"  Dropped {n_dropped} empty geometries")

    return result


# ---------------------------------------------------------------------------
# Manual-download fallback
# ---------------------------------------------------------------------------
def _print_manual_instructions() -> None:
    print()
    print("=" * 60)
    print("MANUAL DOWNLOAD INSTRUCTIONS")
    print("=" * 60)
    print()
    print("The automated download did not succeed.  You can get the")
    print("data manually in three steps:")
    print()
    print("1. Open the Copernicus Land Monitoring Service:")
    print(f"   {COPERNICUS_URL}")
    print()
    print("2. Register for a free account (if you haven't already),")
    print("   then download the CLC 2018 vector package (GeoPackage).")
    print("   Typical filename: U2018_CLC2018_V2020_20u1.gpkg")
    print()
    print("3. Run this script again with --source:")
    print("   python scripts/download_landuse.py \\")
    print("       --source ~/Downloads/U2018_CLC2018_V2020_20u1.gpkg")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download CORINE Land Cover 2018 (Germany) → landuse.gpkg",
    )
    parser.add_argument(
        "--source",
        type=str,
        metavar="FILE",
        help="Path to a local CLC2018 file (GeoPackage, Shapefile, GeoJSON)",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("CORINE Land Cover 2018 → landuse.gpkg")
    print("=" * 60)
    print(f"Output: {OUTPUT_FILE}")
    print()

    # ── 1. Obtain data ───────────────────────────────────────
    if args.source:
        print("Loading from local file …")
        gdf = _load_from_source(args.source)
    else:
        print("Attempting automated download from EEA Discomap …")
        gdf = _download_from_discomap()
        if gdf is None:
            _print_manual_instructions()
            sys.exit(1)

    # ── 2. Clip to Germany if this looks like a European dataset
    #       (Germany alone is ~60-80 k features)
    if len(gdf) > 300_000:
        print(f"\nDataset has {len(gdf):,} features — clipping to Germany …")
        gdf = _clip_to_germany(gdf)

    # ── 3. Process ───────────────────────────────────────────
    print("\nProcessing …")
    gdf = _process(gdf)

    # ── 4. Save ──────────────────────────────────────────────
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    gdf.to_file(OUTPUT_FILE, driver="GPKG")

    # ── 5. Summary ───────────────────────────────────────────
    codes = gdf["class_code"].value_counts().sort_index()
    suitable = gdf[gdf["class_code"].isin(SUITABLE_CODES)]
    total_km2 = gdf.area.sum() / 1e6
    suitable_km2 = suitable.area.sum() / 1e6

    print()
    print("=" * 60)
    print(f"✅  Saved {len(gdf):,} features to {OUTPUT_FILE}")
    print(f"    CRS:  {gdf.crs}")
    print(f"    Size: {OUTPUT_FILE.stat().st_size / 1024 / 1024:.1f} MB")
    print(f"    Unique classes: {len(codes)}")
    print()
    print("  Top classes:")
    for code, count in codes.head(15).items():
        marker = " ◀ suitable" if code in SUITABLE_CODES else ""
        print(f"    {code}: {count:>6,} features{marker}")
    print()
    print(f"  Total area:          {total_km2:>10,.0f} km²")
    print(f"  Suitable-for-PV area:{suitable_km2:>10,.0f} km²"
          f"  ({suitable_km2 / total_km2 * 100:.1f}%)" if total_km2 else "")
    print("=" * 60)


if __name__ == "__main__":
    main()
