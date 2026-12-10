"""Step 7 - Interactive web map (Leaflet via folium) -> outputs/maps/jeddah_healthcare_access.html"""
import folium
import geopandas as gpd
import branca.colormap as cm
from folium.plugins import MarkerCluster, Fullscreen
from config import *

GPKG = PROC / "jeddah.gpkg"
hexes = gpd.read_file(GPKG, layer="h3_access").to_crs(CRS_GEO)
dist = gpd.read_file(GPKG, layer="districts_access").to_crs(CRS_GEO)
fac = gpd.read_file(GPKG, layer="health_facilities").to_crs(CRS_GEO)
for c in ["pop", "tt_phc", "e2sfca", "gap_index", "meta_elderly60", "meta_under5"]:
    hexes[c] = hexes[c].round(1)

m = folium.Map(location=[21.54, 39.20], zoom_start=11, tiles="CartoDB positron", control_scale=True)
Fullscreen().add_to(m)

tt_cm = cm.StepColormap(["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"],
                        index=[0, 5, 10, 15, 20, 30, 80], vmin=0, vmax=80,
                        caption="Drive time to nearest hospital/clinic (min, free-flow)")
folium.GeoJson(
    hexes[["h3", "pop", "tt_phc", "e2sfca", "gap_index", "hotspot", "meta_elderly60", "meta_under5", "geometry"]],
    name="Drive time (H3 res 8)",
    style_function=lambda f: {"fillColor": tt_cm(min(f["properties"]["tt_phc"], 79)), "color": "none", "fillOpacity": 0.6},
    tooltip=folium.GeoJsonTooltip(["pop", "tt_phc", "e2sfca", "gap_index", "hotspot", "meta_elderly60", "meta_under5"],
                                  aliases=["People", "Drive time (min)", "E2SFCA", "Gap index", "Gi* class", "Age 60+", "Under 5"]),
).add_to(m)
tt_cm.add_to(m)

hs_col = {"Hot spot 99%": "#b2182b", "Hot spot 95%": "#ef8a62", "Cold spot 95%": "#67a9cf", "Cold spot 99%": "#2166ac"}
folium.GeoJson(
    hexes[hexes.hotspot != "Not significant"][["hotspot", "gap_index", "geometry"]],
    name="Gi* hot/cold spots of poor access", show=False,
    style_function=lambda f: {"fillColor": hs_col[f["properties"]["hotspot"]], "color": "none", "fillOpacity": 0.7},
    tooltip=folium.GeoJsonTooltip(["hotspot", "gap_index"], aliases=["Class", "Gap index"]),
).add_to(m)

d = dist[["name", "name:en", "pop", "pop_outside_2km", "pct_outside_2km", "mean_tt_min", "priority_rank", "geometry"]].copy()
d = d.rename(columns={"name:en": "name_en"}).round(1)
folium.GeoJson(
    d, name="District priority ranking", show=False,
    style_function=lambda f: {"fillColor": "#d7301f" if f["properties"]["priority_rank"] <= 10 else "#fdd49e",
                              "color": "#555", "weight": 0.6, "fillOpacity": 0.45},
    tooltip=folium.GeoJsonTooltip(["priority_rank", "name_en", "name", "pop", "pop_outside_2km", "pct_outside_2km", "mean_tt_min"],
                                  aliases=["Priority rank", "District", "الحي", "People", "> 2 km", "% > 2 km", "Mean drive (min)"]),
).add_to(m)

colors = {"Hospital": "red", "Clinic / Primary care": "blue", "Pharmacy": "green", "Dentist": "purple", "Other health service": "gray"}
for t, c in colors.items():
    fg = folium.FeatureGroup(name=f"{t} ({(fac.facility_type == t).sum()})", show=t != "Pharmacy")
    for r in fac[fac.facility_type == t].itertuples():
        nm = getattr(r, "name", None) or "unnamed"
        folium.CircleMarker([r.geometry.y, r.geometry.x], radius=5 if t == "Hospital" else 3.5, color=c,
                            fill=True, fill_opacity=0.9, weight=1, tooltip=f"{t}: {nm}").add_to(fg)
    fg.add_to(m)
folium.LayerControl(collapsed=False).add_to(m)
title = ("<div style='position:fixed;top:10px;left:50px;z-index:9999;background:white;padding:6px 10px;"
         "border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:14px Arial'>"
         "<b>Jeddah healthcare accessibility</b><br><span style='font-size:11px'>OSM facilities, GHSL 2020 population, "
         "network drive time, E2SFCA, Gi* &middot; Safwan Alghamdi</span></div>")
m.get_root().html.add_child(folium.Element(title))
out = MAPS / "jeddah_healthcare_access.html"
m.save(out)
print("saved", out, round(out.stat().st_size / 1e6, 1), "MB")
