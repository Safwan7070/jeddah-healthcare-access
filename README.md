# Jeddah Healthcare Accessibility

**Who in Jeddah lives far from a hospital or clinic, and where should new primary care go first?**

An open-data GIS pipeline for Jeddah Governorate, Saudi Arabia (about 5.2 M people). It combines OpenStreetMap health facilities and roads with high-resolution population grids and measures access four ways:

* straight-line catchments
* drive times on the road network
* a supply-demand accessibility index (E2SFCA)
* statistically significant hot spots of poor access

The results are aggregated to H3 hexagons and to neighbourhoods, then ranked to show where provision should be investigated first.

![Drive time to nearest hospital or clinic](outputs/figures/03_drive_time.png)

## Key findings (GHSL 2020 population, OSM snapshot 2026-12-10)

| Metric | Value |
|---|---|
| Health facilities mapped in OSM (cleaned) | 367 (83 hospitals, 41 clinics, 233 pharmacies, 10 other) |
| People within **2 km** (straight line) of a hospital/clinic | **3.45 M (66.7 %)**; 1.72 M outside |
| People within **10 min** free-flow drive of a hospital/clinic | **3.89 M (75.2 %)** |
| People within **15 min** drive | 4.51 M (87.2 %) |
| Population-weighted median drive to nearest hospital | 6.0 min |
| Within 10 min if peak traffic doubles travel times | 47.9 % |
| People living in significant Gi* **hot spots** of poor access | ~394 k |
| Residents aged 60+ / under 5 in hexagons more than 10 min from care | ~81 k / ~135 k |

**Priority districts.** The ranking combines people outside 2 km, the access-gap index and the share of people more than 10 min away. The top three are Al Harazat (~159 k people, all outside 2 km), As Sarawat (~68 k, mean drive 23 min) and Ar Rughamah (~100 k outside 2 km). The full ranking is in [`outputs/tables/district_priority_ranking.csv`](outputs/tables/district_priority_ranking.csv).

**Population model uncertainty.** Coverage depends strongly on which population grid is used. Within 10 minutes it is 75.7 % with GHSL, 62.2 % with WorldPop and 54.3 % with Meta HRSL. The other two models place more people on the urban fringe. See [`sensitivity_analysis.csv`](outputs/tables/sensitivity_analysis.csv).

| Buffers (course method) | E2SFCA index | Gi* hot spots | Priority districts |
|---|---|---|---|
| ![](outputs/figures/02_buffer_coverage.png) | ![](outputs/figures/04_e2sfca_h3.png) | ![](outputs/figures/05_hotspots_gi.png) | ![](outputs/figures/06_district_priority.png) |

![Coverage curves and sensitivity](outputs/figures/07_charts_coverage_sensitivity.png)

An interactive map is in [`outputs/maps/jeddah_healthcare_access.html`](outputs/maps/jeddah_healthcare_access.html). Download the file and open it in a browser. It has layers for drive time, hot spots, district ranking and facilities.

## Methods

| Step | Script | What it does |
|---|---|---|
| 0 | `s00_download_data.py` | Downloads the raw open data: geoBoundaries ADM2, OSM via Overpass (roads queried in latitude bands), GHSL tile, WorldPop, and the Meta HRSL rasters from HDX |
| 1 | `s01_prepare_aoi_osm.py` | Selects the Jeddah ADM2 polygon, converts the Overpass JSON to geometries, classifies facilities and removes duplicates (same name and type within 50 m, or a point inside a mapped hospital footprint) |
| 2 | `s02_population.py` | Clips the GHSL 2020 (90 m), WorldPop 2020 (100 m) and Meta HRSL 2020 (30 m) grids, including the 60+, under-5 and women 15-49 layers. The national Meta rasters are read straight from the zip with `/vsizip/` |
| 3 | `s03_accessibility.py` | **A.** 1 km and 2 km Euclidean catchments. **B.** A directed road graph from OSM (about 180 k nodes), cut down to its strongly connected core, with class-based speeds and multi-source Dijkstra to get drive time from every populated cell. **C.** E2SFCA (Luo & Qi 2009) with a 15-min Gaussian catchment |
| 4 | `s04_h3_districts_hotspots.py` | H3 res-8 aggregation (the same grid as my traffic-accident prediction project), access-gap index, Getis-Ord Gi* (3 km band, Benjamini-Hochberg FDR), district ranking, and sensitivity to population source and congestion |
| 5 | `s05_maps_figures.py` | Map figures with full cartographic elements (title, legend, scale, north arrow, CRS, credits) |
| 6 | `s06_export_gis.py` | Shapefile export for ArcMap, ArcGIS Pro or QGIS |
| 7 | `s07_webmap.py` | Interactive Leaflet map |

All distances and areas are computed in **WGS 84 / UTM zone 37N (EPSG:32637)**.

The same buffer workflow was also built in **ArcMap 10.3** with arcpy for the course submission:

* Project
* Clip
* Buffer and dissolve
* Raster to Point
* Select Layer By Location
* Spatial Join

ArcMap gives identical numbers: 40.9 % within 1 km and 66.7 % within 2 km. The script is [`arcmap/build_course_project_arcmap.py`](arcmap/build_course_project_arcmap.py).

![ArcMap layout](outputs/figures/00_arcmap_course_layout.png)

## Run it

```bash
pip install -r requirements.txt
python run_all.py --download   # first run: fetch raw data (~350 MB), then process
python run_all.py              # re-run processing only
```

## Limitations

* **OSM completeness.** OSM is volunteer-mapped. The 124 hospitals and clinics are fewer than the official count of facilities in Jeddah, so coverage is a lower bound until the list is validated against the Ministry of Health or Jeddah Health Cluster registers.
* **Free-flow speeds.** Drive times assume class-based speed limits with no congestion. A doubling of travel times is tested as a peak-hour scenario.
* **Modelled population.** The population grids are modelled, not census counts, and the three sources disagree (see above). The Meta demographic layers are the total surface multiplied by national age ratios, so they are reported as counts rather than used as a spatial vulnerability signal.
* **Proximity only.** Proximity is not access. Capacity, opening hours, specialties, cost and waiting times are not modelled. Without bed or staff data, the E2SFCA supply weights clinics as 0.5 of a hospital.
* **Screening tool.** This is a screening analysis, not an official health-planning decision.

## Data and licences

| Data | Licence |
|---|---|
| OpenStreetMap | © OpenStreetMap contributors, ODbL 1.0 |
| GHSL GHS-POP R2023A | European Commission JRC, CC BY 4.0 |
| WorldPop | CC BY 4.0 |
| Meta & CIESIN HRSL | CC BY 4.0 |
| geoBoundaries | CC BY-SA 2.0 |

Raw data are not committed. Run `s00_download_data.py` to fetch them.

Code: MIT licence.

---

Safwan Alghamdi, B.Sc. Data Science, University of Jeddah. Built for the GIS course (Project 6: Healthcare Facility Coverage) and extended as a portfolio project.
