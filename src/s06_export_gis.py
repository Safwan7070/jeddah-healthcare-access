"""Step 6 - Export for ArcMap / ArcGIS Pro / QGIS.

* Source_Data: lightly processed inputs in WGS 84 (the ArcMap course workflow re-projects,
  clips and buffers them itself).
* Results: analysis outputs in UTM 37N as shapefiles (UTF-8 .cpg for Arabic names).
"""
import shutil
import geopandas as gpd
import pandas as pd
from config import *

GPKG = PROC / "jeddah.gpkg"
OUT = ROOT / "outputs" / "gis_export"
SRC = OUT / "Source_Data"
RES = OUT / "Results_UTM37N"
for p in (SRC, RES):
    p.mkdir(parents=True, exist_ok=True)


def shp(gdf, path, rename=None):
    g = gdf.copy()
    if rename:
        g = g.rename(columns=rename)
    keep = [c for c in g.columns if c == "geometry" or len(c) <= 10]
    g = g[keep]
    for c in g.columns:
        if c != "geometry" and g[c].dtype == object:
            g[c] = g[c].astype(str).replace({"None": "", "nan": ""}).str.slice(0, 254)
    g.to_file(path, driver="ESRI Shapefile", encoding="utf-8")


aoi = gpd.read_file(GPKG, layer="aoi_jeddah_adm2")
shp(aoi, SRC / "Jeddah_ADM2_geoBoundaries.shp", {"shapeName": "name", "shapeID": "shape_id"})
fac = gpd.read_file(GPKG, layer="health_facilities")
shp(fac, SRC / "OSM_health_facilities.shp", {"facility_type": "fac_type", "name:en": "name_en", "name:ar": "name_ar",
                                             "healthcare": "hc_tag", "operator:type": "op_type"})
dist = gpd.read_file(GPKG, layer="osm_districts")
dist = dist[dist.admin_level == "10"]
shp(dist, SRC / "OSM_districts.shp", {"name:en": "name_en", "name:ar": "name_ar", "admin_level": "adm_level"})
roads = gpd.read_file(GPKG, layer="osm_roads")
shp(roads, SRC / "OSM_roads.shp")
shutil.copy(PROC / "ghsl_pop2020_jeddah.tif", SRC / "GHSL_POP_2020_Jeddah.tif")

# results
pa = gpd.read_file(GPKG, layer="pop_access").to_crs(CRS_UTM)
shp(pa[["cell_id", "pop", "dist_hospital_m", "dist_primary_or_hospital_m", "tt_hospital_min",
        "tt_primary_or_hospital_min", "tt_pharmacy_min", "e2sfca", "geometry"]],
    RES / "pop_cells_access.shp",
    {"dist_hospital_m": "d_hosp_m", "dist_primary_or_hospital_m": "d_phc_m", "tt_hospital_min": "tt_hosp",
     "tt_primary_or_hospital_min": "tt_phc", "tt_pharmacy_min": "tt_pharm"})
h = gpd.read_file(GPKG, layer="h3_access").to_crs(CRS_UTM)
shp(h, RES / "h3_res8_access.shp", {"meta_elderly60": "elderly60", "meta_under5": "under5", "meta_wra15_49": "wra15_49",
                                    "meta_total2020": "meta_pop", "worldpop2020": "worldpop", "gap_index": "gap_idx",
                                    "priority_score": "prio_scr", "share_elderly": "sh_elderly", "share_under5": "sh_under5",
                                    "gi_p_fdr": "gi_p_fdr"})
d = gpd.read_file(GPKG, layer="districts_access").to_crs(CRS_UTM)
shp(d, RES / "districts_priority.shp", {"name:en": "name_en", "pop_outside_2km": "pop_out2k", "pct_outside_2km": "pct_out2k",
                                        "pop_over_10min": "pop_10min", "pct_over_10min": "pct_10min", "mean_tt_min": "mean_tt",
                                        "meta_elderly60": "elderly60", "meta_under5": "under5", "mean_gap_index": "gap_idx",
                                        "rank_pop_outside": "rank_out", "priority_rank": "prio_rank"})
for g in ["hospital", "primary_or_hospital"]:
    for m in BUFFER_DISTANCES:
        b = gpd.read_file(GPKG, layer=f"buffer_{g}_{m}m")
        shp(b, RES / f"buffer_{g.replace('primary_or_hospital', 'phc_hosp')}_{m}m.shp")
s = gpd.read_file(GPKG, layer="supply_e2sfca").to_crs(CRS_UTM)
shp(s[["fac_id", "name", "facility_type", "supply", "R_per100k", "geometry"]], RES / "facilities_e2sfca_supply.shp",
    {"facility_type": "fac_type", "R_per100k": "R_100k"})
print(sorted(p.name for p in OUT.rglob("*.shp")))
