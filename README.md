# SolarCheck — Land Suitability Analysis for Solar Projects

SolarCheck is a lightweight web application that evaluates the suitability of land for ground-mounted solar installations based on geospatial data.

It combines land-use data, protected areas, and spatial filtering to provide instant insights into potential solar development sites.

---

## Features

- **Location-based analysis** (via address search)
- **Interactive map** with candidate parcels
- **Land-use filtering** (CORINE Land Cover)
- **Protected area exclusion** (BfN datasets)
- **Minimum parcel size filtering**
- **Suitability scoring system**
- **Top parcel highlighting**
- **Lead capture for project follow-up**

---

## Tech Stack

**Backend**
- FastAPI
- GeoPandas
- Shapely
- Rasterio (planned)
- rasterstats (planned)

**Frontend**
- Vanilla HTML / CSS / JavaScript
- Leaflet (map rendering)

**Data**
- CORINE Land Cover (CLC2018)
- BfN protected areas (WFS)

---

## Project Structure
renewable_energy/
├── backend/
│   ├── main.py
│   ├── routers/
│   ├── services/
│   ├── scripts/
│   └── data/
│       ├── vector/
│       └── raster/
│
├── frontend/
│   ├── solarcheck_werbung.html   # Landing page
│   ├── land.html                 # Analysis tool
│   ├── css/
│   └── js/

---

## How It Works

1. User enters a location (address or coordinates)
2. Backend loads spatial data (land use + protected areas)
3. Pipeline:
   - Exclude unsuitable land (urban, forest, water, etc.)
   - Remove protected areas
   - Filter parcels < 1 ha
4. Remaining parcels are scored based on:
   - Land-use quality
   - Parcel size
   - (Planned) solar irradiation, slope, aspect
5. Results are visualized on an interactive map

---

## Getting Started 

### 1. Install dependencies
```bash
cd backend
pip install -r requirements.txt

``` 


Run backend 
```bash
uvicorn main:app --reload
```


Open in Browser
http://127.0.0.1:8000
