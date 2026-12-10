"""Step 1 - Study area and OpenStreetMap layers.

* Selects the Jeddah Governorate (ADM2) polygon from geoBoundaries.
* Converts the Overpass JSON responses into clean GeoDataFrames.
* Cleans health facilities: classifies type, removes duplicates (same name within 50 m,
  or a node lying inside a mapped hospital polygon), clips to the governorate.
"""
import json
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, LineString, Polygon, MultiPolygon
from shapely.ops import unary_union, polygonize
from config import *


def load_aoi():
    adm2 = gpd.read_file(ADM2_FILE)
    aoi = adm2[adm2["shapeName"] == ADM2_NAME].to_crs(CRS_GEO)
    assert len(aoi) == 1, "Jeddah ADM2 feature not found"
    return aoi[["shapeName", "shapeID", "geometry"]].reset_index(drop=True)


def element_geometry(e):
    """Overpass element -> shapely geometry (point for nodes/centres, line/polygon for geom)."""
    if e["type"] == "node":
        return Point(e["lon"], e["lat"])
    if "geometry" in e and e["type"] == "way":
        coords = [(p["lon"], p["lat"]) for p in e["geometry"] if p]
        if len(coords) >= 4 and coords[0] == coords[-1]:
            return Polygon(coords)
        return LineString(coords) if len(coords) > 1 else None
    if e["type"] == "relation" and "members" in e:
        lines = []
        for m in e["members"]:
            if m.get("type") == "way" and m.get("geometry") and m.get("role") in ("outer", "", None):
                pts = [(p["lon"], p["lat"]) for p in m["geometry"] if p]
                if len(pts) > 1:
                    lines.append(LineString(pts))
        polys = list(polygonize(unary_union(lines))) if lines else []
        if polys:
            return MultiPolygon(polys) if len(polys) > 1 else polys[0]
    if "center" in e:
        return Point(e["center"]["lon"], e["center"]["lat"])
    return None


def overpass_to_gdf(osm_json):
    rows = []
    for e in osm_json["elements"]:
        g = element_geometry(e)
        if g is None or g.is_empty:
            continue
        tags = e.get("tags", {})
        rows.append({"osm_type": e["type"], "osm_id": e["id"], **tags, "geometry": g})
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS_GEO)


def classify_health(row):
    a, h = str(row.get("amenity", "")), str(row.get("healthcare", ""))
    if a == "hospital" or h == "hospital":
        return "Hospital"
    if a in ("clinic", "doctors") or h in ("clinic", "doctor", "centre", "polyclinic"):
        return "Clinic / Primary care"
    if a == "dentist" or h == "dentist":
        return "Dentist"
    if a == "pharmacy" or h == "pharmacy":
        return "Pharmacy"
    if h in ("laboratory", "blood_donation", "rehabilitation", "physiotherapist",
             "optometrist", "alternative", "psychotherapist", "audiologist"):
        return "Other health service"
    return "Other health service"


def clean_health(gdf, aoi):
    keep = [c for c in ["osm_type", "osm_id", "name", "name:en", "name:ar", "amenity",
                        "healthcare", "healthcare:speciality", "operator", "operator:type",
                        "emergency", "beds", "opening_hours", "addr:city", "geometry"] if c in gdf]
    g = gdf[keep].copy()
    g["facility_type"] = g.apply(classify_health, axis=1)
    # polygons -> representative points but remember footprints for de-duplication
    polys = g[g.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(CRS_UTM)
    g = g.to_crs(CRS_UTM)
    g["geometry"] = g.geometry.representative_point()
    g = gpd.clip(g, aoi.to_crs(CRS_UTM))
    n0 = len(g)
    # (1) node that lies inside a mapped hospital/clinic footprint of the same type -> duplicate
    hosp_fp = polys[polys.apply(classify_health, axis=1).isin(["Hospital"])]
    if len(hosp_fp):
        inside = gpd.sjoin(g[g.osm_type == "node"], hosp_fp[["geometry"]], predicate="within")
        dup_ids = inside[inside.facility_type == "Hospital"].osm_id.unique()
        g = g[~((g.osm_type == "node") & g.osm_id.isin(dup_ids))]
    # (2) same normalised name + same type within 50 m -> duplicate
    g["name_norm"] = g.get("name", pd.Series(index=g.index, dtype=str)).fillna("").str.strip().str.lower()
    g = g.reset_index(drop=True)
    drop = set()
    named = g[g.name_norm != ""]
    for _, grp in named.groupby(["name_norm", "facility_type"]):
        if len(grp) < 2:
            continue
        idx = list(grp.index)
        for i in range(len(idx)):
            for j in range(i + 1, len(idx)):
                if idx[j] not in drop and g.geometry[idx[i]].distance(g.geometry[idx[j]]) < 50:
                    drop.add(idx[j])
    g = g.drop(index=list(drop)).drop(columns="name_norm")
    g["fac_id"] = range(1, len(g) + 1)
    print(f"health facilities: {n0} in AOI -> {len(g)} after de-duplication")
    return g.to_crs(CRS_GEO), n0


def roads_gdf(aoi):
    j = json.load(open(OSM_ROADS))
    rows = []
    for e in j["elements"]:
        coords = [(p["lon"], p["lat"]) for p in e.get("geometry", []) if p]
        if len(coords) < 2:
            continue
        t = e.get("tags", {})
        rows.append({"osm_id": e["id"], "highway": t.get("highway"), "name": t.get("name"),
                     "oneway": t.get("oneway"), "maxspeed": t.get("maxspeed"),
                     "lanes": t.get("lanes"), "geometry": LineString(coords)})
    r = gpd.GeoDataFrame(rows, crs=CRS_GEO)
    return gpd.clip(r, aoi)


if __name__ == "__main__":
    aoi = load_aoi()
    aoi.to_file(PROC / "jeddah.gpkg", layer="aoi_jeddah_adm2", driver="GPKG")
    layers = json.load(open(OSM_LAYERS))
    stats = {}
    for name, js in layers.items():
        g = overpass_to_gdf(js)
        if name == "health" or name == "healthcare":
            continue
        if name in ("districts",):
            g = g[g.geom_type.isin(["Polygon", "MultiPolygon"])]
        g = gpd.clip(g, aoi) if len(g) else g
        cols = [c for c in g.columns if c in ("osm_type", "osm_id", "name", "name:en", "name:ar",
                "amenity", "leisure", "landuse", "shop", "tourism", "highway", "place",
                "admin_level", "boundary", "public_transport", "religion", "geometry")]
        g = g[cols]
        g.to_file(PROC / "jeddah.gpkg", layer=f"osm_{name}", driver="GPKG")
        stats[name] = len(g)
    hc_raw = overpass_to_gdf(layers["healthcare"])
    hc, n_aoi = clean_health(hc_raw, aoi)
    hc.to_file(PROC / "jeddah.gpkg", layer="health_facilities", driver="GPKG")
    stats["healthcare_raw"] = len(hc_raw)
    stats["healthcare_in_aoi"] = n_aoi
    stats["healthcare_clean"] = len(hc)
    rd = roads_gdf(aoi)
    rd.to_file(PROC / "jeddah.gpkg", layer="osm_roads", driver="GPKG")
    stats["roads"] = len(rd)
    pd.Series(stats).to_csv(TAB / "osm_layer_counts.csv", header=["features"])
    print(pd.Series(stats))
    print(hc.facility_type.value_counts())
    hc.facility_type.value_counts().to_csv(TAB / "health_facilities_by_type.csv", header=["count"])
