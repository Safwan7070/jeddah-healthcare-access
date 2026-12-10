"""Shared paths and constants for the Jeddah healthcare accessibility pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "outputs" / "figures"
TAB = ROOT / "outputs" / "tables"
MAPS = ROOT / "outputs" / "maps"
for p in (PROC, FIG, TAB, MAPS):
    p.mkdir(parents=True, exist_ok=True)

# Geographic CRS of the sources and the metric CRS used for all distances/areas
CRS_GEO = "EPSG:4326"
CRS_UTM = "EPSG:32637"  # WGS 84 / UTM zone 37N (covers Jeddah, 36-42E)

ADM2_FILE = RAW / "01_Boundaries/ADM2/geoBoundaries-SAU-ADM2.geojson"
ADM2_NAME = "Jiddah"

def _first(*names):
    for n in names:
        if (RAW / n).exists():
            return RAW / n
    return RAW / names[-1]


# snapshot used for the published results (2026-12-10) or a fresh download from s00
OSM_LAYERS = _first("02_OSM/OSM_Jeddah_layers_overpass_2026-12-10.json", "02_OSM/OSM_Jeddah_layers_overpass.json")
OSM_ROADS = _first("02_OSM/OSM_Jeddah_roads_overpass_2026-12-10.json", "02_OSM/OSM_Jeddah_roads_overpass.json")

GHSL_POP_ZIP = RAW / "03_Population/GHSL/GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R7_C22.zip"
WORLDPOP_TIF = RAW / "03_Population/WorldPop/sau_ppp_2020_constrained.tif"
META_DIR = RAW / "03_Population/Meta_HRSL_demographics"
KONTUR_GZ = RAW / "03_Population/Kontur_H3/kontur_population_SA_20261201.gpkg.gz"

# Catchment thresholds (metres) from the course brief, plus a network travel-time set
BUFFER_DISTANCES = [1000, 2000]
DRIVE_MINUTES = [5, 10, 15]
H3_RES = 8  # ~0.74 km2 hexagons, same resolution as the senior-project accident grid
