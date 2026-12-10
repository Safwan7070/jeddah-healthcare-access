"""Step 0 - Download the raw open datasets into data/raw/ (same layout the pipeline expects).

Sources (all open licences, see docs/DATA_SOURCES.md):
  geoBoundaries SAU ADM2, OpenStreetMap (Overpass API), GHSL GHS-POP R2023A tile R7_C22,
  WorldPop 2020 constrained (SAU), Meta/CIESIN HRSL 2020 demographic rasters (HDX).
The Meta rasters are national 30 m files (~75 MB zipped each); the pipeline reads them
straight from the zip with GDAL's /vsizip/ so they never need to be extracted.
"""
import json
import time
import urllib.parse
import urllib.request
from config import RAW

BBOX = (20.89, 38.93, 22.33, 39.46)  # south, west, north, east (Jeddah ADM2 extent)
FILES = {
    "01_Boundaries/ADM2/geoBoundaries-SAU-ADM2.geojson":
        "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/SAU/ADM2/geoBoundaries-SAU-ADM2.geojson",
    "03_Population/GHSL/GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R7_C22.zip":
        "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/"
        "GHS_POP_E2020_GLOBE_R2023A_4326_3ss/V1-0/tiles/GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R7_C22.zip",
    "03_Population/WorldPop/sau_ppp_2020_constrained.tif":
        "https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/2020/BSGM/SAU/sau_ppp_2020_constrained.tif",
    "03_Population/Meta_HRSL_demographics/sau_general_2020_geotiff.zip":
        "https://data.humdata.org/dataset/14b288ca-1855-4025-9f01-41cba548e6f6/resource/44baa2f6-b6d8-4018-b9c6-fd81b493ec22/download/sau_general_2020_geotiff.zip",
    "03_Population/Meta_HRSL_demographics/sau_elderly_60_plus_2020_geotiff.zip":
        "https://data.humdata.org/dataset/14b288ca-1855-4025-9f01-41cba548e6f6/resource/eb9bd2b2-8a21-41c2-8701-833f5788d1d4/download/sau_elderly_60_plus_2020_geotiff.zip",
    "03_Population/Meta_HRSL_demographics/sau_children_under_five_2020_geotiff.zip":
        "https://data.humdata.org/dataset/14b288ca-1855-4025-9f01-41cba548e6f6/resource/bfe7a324-a107-41d7-8125-8d4fff352186/download/sau_children_under_five_2020_geotiff.zip",
    "03_Population/Meta_HRSL_demographics/sau_women_of_reproductive_age_15_49_2020_geotiff.zip":
        "https://data.humdata.org/dataset/14b288ca-1855-4025-9f01-41cba548e6f6/resource/080ad8f0-c08f-4e9b-8779-5d159a6c352d/download/sau_women_of_reproductive_age_15_49_2020_geotiff.zip",
}

B = "({},{},{},{})".format(*BBOX)
OVERPASS = {
    "healthcare": f'[out:json][timeout:300];(nwr["amenity"~"^(hospital|clinic|doctors|pharmacy|dentist)$"]{B};nwr["healthcare"]{B};);out center tags;',
    "districts": f'[out:json][timeout:300];(relation["boundary"="administrative"]["admin_level"~"^(5|6|7|8|9|10)$"]{B};);out geom;',
    "places": f'[out:json][timeout:300];(node["place"~"^(city|town|village|suburb|neighbourhood|quarter|hamlet)$"]{B};);out;',
}
ROAD_Q = ('[out:json][timeout:300];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|'
          'living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|road)$"]({},38.93,{},39.46);out geom;')
LAT_BANDS = [(20.89, 21.25), (21.25, 21.45), (21.45, 21.6), (21.6, 21.75), (21.75, 21.95), (21.95, 22.33)]


def get(url, data=None, retries=4):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "jeddah-healthcare-access/1.0"})
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.read()
        except Exception as e:  # overpass 429/504 etc.
            print("  retry", i + 1, e)
            time.sleep(20 * (i + 1))
    raise RuntimeError(url)


def overpass(q):
    return json.loads(get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode()))


if __name__ == "__main__":
    for rel, url in FILES.items():
        p = RAW / rel
        if p.exists():
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", rel)
        p.write_bytes(get(url))
    osm_dir = RAW / "02_OSM"
    osm_dir.mkdir(parents=True, exist_ok=True)
    layers = osm_dir / "OSM_Jeddah_layers_overpass.json"
    if not layers.exists():
        layers.write_text(json.dumps({k: overpass(q) for k, q in OVERPASS.items()}))
    roads = osm_dir / "OSM_Jeddah_roads_overpass.json"
    if not roads.exists():  # split in latitude bands to stay under Overpass limits
        seen = {}
        for s, n in LAT_BANDS:
            for e in overpass(ROAD_Q.format(s, n))["elements"]:
                seen[e["id"]] = e
        roads.write_text(json.dumps({"elements": list(seen.values())}))
    print("raw data ready in", RAW)
