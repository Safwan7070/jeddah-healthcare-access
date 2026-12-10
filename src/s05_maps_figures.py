"""Step 5 - Cartographic outputs (PNG + PDF) and charts.

Every map carries title, legend, scale bar, north arrow, CRS, source credits, date and author,
as required by the course brief.
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyArrow
from matplotlib.lines import Line2D
from matplotlib.colors import ListedColormap, BoundaryNorm
from config import *

AUTHOR = "Safwan Alghamdi - University of Jeddah"
DATE = "December 2026"
CREDITS = ("Data: (c) OpenStreetMap contributors (ODbL 1.0); GHSL GHS-POP R2023A (EC JRC, CC BY 4.0); "
           "Meta/CIESIN HRSL 2020 (CC BY 4.0); geoBoundaries SAU ADM2 (CC BY-SA 2.0)")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})

GPKG = PROC / "jeddah.gpkg"
aoi = gpd.read_file(GPKG, layer="aoi_jeddah_adm2").to_crs(CRS_UTM)
fac = gpd.read_file(GPKG, layer="health_facilities").to_crs(CRS_UTM)
pop = gpd.read_file(GPKG, layer="pop_access").to_crs(CRS_UTM)
show = pop[pop["pop"] >= 5]  # hide near-empty modelled desert cells on maps
hexes = gpd.read_file(GPKG, layer="h3_access").to_crs(CRS_UTM)
dist = gpd.read_file(GPKG, layer="districts_access").to_crs(CRS_UTM)
roads = gpd.read_file(GPKG, layer="osm_roads").to_crs(CRS_UTM)
major = roads[roads.highway.isin(["motorway", "trunk", "primary"])]

# urban frame (where >99% of people live) instead of the whole desert governorate
xmin, ymin, xmax, ymax = pop.total_bounds
_o = pop.sort_values("pop", ascending=False)
_core = _o.iloc[: int(np.searchsorted(_o["pop"].cumsum().values, 0.97 * pop["pop"].sum()))]
qx = np.quantile(_core.geometry.x, [0.0, 1.0]); qy = np.quantile(_core.geometry.y, [0.0, 1.0])
FRAME = (qx[0] - 3000, qy[0] - 3000, qx[1] + 3000, qy[1] + 3000)
TYPE_STYLE = {"Hospital": ("#c0392b", "P", 46), "Clinic / Primary care": ("#2471a3", "o", 18),
              "Pharmacy": ("#27ae60", ".", 10), "Dentist": ("#8e44ad", "s", 12),
              "Other health service": ("#7f8c8d", "^", 12)}


def furniture(ax, title, subtitle=None):
    ax.set_xlim(FRAME[0], FRAME[2]); ax.set_ylim(FRAME[1], FRAME[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlabel(""); ax.set_ylabel("")
    ax.set_title(title, fontsize=12.5, fontweight="bold", loc="left", pad=22)
    if subtitle:
        ax.text(0, 1.008, subtitle, transform=ax.transAxes, fontsize=7.6, color="#444", va="bottom", wrap=True)
    # scale bar 10 km
    x0 = FRAME[0] + 0.05 * (FRAME[2] - FRAME[0]); y0 = FRAME[3] - 0.06 * (FRAME[3] - FRAME[1])
    for i, c in enumerate(["k", "w"]):
        ax.add_patch(plt.Rectangle((x0 + i * 5000, y0), 5000, 600, fc=c, ec="k", lw=0.8, zorder=10))
    ax.text(x0, y0 + 900, "0", ha="center", fontsize=7, zorder=10)
    ax.text(x0 + 5000, y0 + 900, "5", ha="center", fontsize=7, zorder=10)
    ax.text(x0 + 10000, y0 + 900, "10 km", ha="center", fontsize=7, zorder=10)
    # north arrow
    nx_, ny_ = FRAME[2] - 0.07 * (FRAME[2] - FRAME[0]), FRAME[3] - 0.12 * (FRAME[3] - FRAME[1])
    ax.add_patch(FancyArrow(nx_, ny_, 0, 4500, width=900, head_width=2600, head_length=2200, fc="k", ec="k", zorder=10))
    ax.text(nx_, ny_ + 7300, "N", ha="center", fontsize=12, fontweight="bold", zorder=10)
    import textwrap
    ax.text(0.0, -0.01, f"CRS: WGS 84 / UTM zone 37N (EPSG:32637)  |  {AUTHOR}  |  {DATE}\n" + "\n".join(textwrap.wrap(CREDITS, 105)),
            transform=ax.transAxes, fontsize=6.3, va="top", color="#333")


def base(ax):
    gpd.GeoSeries([aoi.union_all()]).plot(ax=ax, fc="#f4f1ea", ec="#999", lw=0.6, zorder=0)
    major.plot(ax=ax, color="#b3b3b3", lw=0.5, zorder=1)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=220, bbox_inches="tight")
    fig.savefig(MAPS / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


# 1 ---- facilities over population density
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
pd_ = show.copy(); pd_["dens"] = pd_["pop"] / (90 * 90 / 1e6)
pd_.plot(ax=ax, column="dens", cmap="YlOrBr", markersize=1.2, scheme="NaturalBreaks", k=6,
         legend=True, legend_kwds={"title": "People per km2 (GHSL 2020)", "loc": "center right", "fontsize": 7, "title_fontsize": 7.5, "fmt": "{:,.0f}"}, zorder=2)
handles = []
for t, (c, m, s) in TYPE_STYLE.items():
    f = fac[fac.facility_type == t]
    if len(f):
        f.plot(ax=ax, color=c, marker=m, markersize=s, edgecolor="white", linewidth=0.3, zorder=5)
        handles.append(Line2D([], [], color=c, marker=m, ls="", ms=7, label=f"{t} ({len(f)})"))
ax.add_artist(ax.legend(handles=handles, title="OSM health facilities", loc="lower right", fontsize=7, title_fontsize=8, framealpha=.9))
furniture(ax, "Health facilities and population density, Jeddah", "OpenStreetMap facilities (cleaned) over GHSL 2020 population grid")
save(fig, "01_facilities_population")

# 2 ---- course requirement: 1 km / 2 km buffers
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
b1 = gpd.read_file(GPKG, layer="buffer_primary_or_hospital_1000m").to_crs(CRS_UTM)
b2 = gpd.read_file(GPKG, layer="buffer_primary_or_hospital_2000m").to_crs(CRS_UTM)
outside = show[show.dist_primary_or_hospital_m > 2000]
outside.plot(ax=ax, column="pop", cmap="Reds", markersize=1.5, vmin=0, vmax=outside["pop"].quantile(.98), zorder=2)
b2.plot(ax=ax, fc="#9ecae1", ec="#3182bd", alpha=0.45, lw=0.6, zorder=3)
b1.plot(ax=ax, fc="#3182bd", ec="#08519c", alpha=0.45, lw=0.6, zorder=4)
hf = fac[fac.facility_type.isin(["Hospital", "Clinic / Primary care"])]
hf.plot(ax=ax, color="k", markersize=6, zorder=6)
cov = pd.read_csv(TAB / "coverage_summary.csv")
c = cov[(cov.facility_group == "primary_or_hospital") & (cov.method == "Euclidean buffer")].set_index("threshold")
ax.legend(handles=[Patch(fc="#3182bd", alpha=.6, label=f"1 km catchment ({c.loc['1 km','pct_covered']:.1f}% of people)"),
                   Patch(fc="#9ecae1", alpha=.6, label=f"2 km catchment ({c.loc['2 km','pct_covered']:.1f}% of people)"),
                   Patch(fc="#de2d26", label=f"Populated cells outside 2 km ({c.loc['2 km','pop_outside']/1e6:.2f} M people)"),
                   Line2D([], [], color="k", marker="o", ls="", ms=4, label=f"Hospitals & clinics ({len(hf)})")],
          loc="lower right", fontsize=7, title="Healthcare coverage", title_fontsize=8, framealpha=.9)
furniture(ax, "Healthcare coverage: 1 km and 2 km catchments", "Euclidean buffers around hospitals and clinics (OSM) over GHSL 2020 population")
save(fig, "02_buffer_coverage")

# 3 ---- network drive time
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
bins = [0, 5, 10, 15, 20, 30, 1e9]
cols = ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"]
cmap = ListedColormap(cols); norm = BoundaryNorm(bins, cmap.N)
show.plot(ax=ax, column="tt_primary_or_hospital_min", cmap=cmap, norm=norm, markersize=1.2, zorder=2)
roads[roads.highway.isin(["motorway", "trunk"])].plot(ax=ax, color="#555", lw=0.6, zorder=3)
hf.plot(ax=ax, color="k", markersize=5, zorder=6)
labels = ["< 5 min", "5-10 min", "10-15 min", "15-20 min", "20-30 min", "> 30 min"]
ax.legend(handles=[Patch(fc=c_, label=l) for c_, l in zip(cols, labels)] + [Line2D([], [], color="k", marker="o", ls="", ms=4, label="Hospital / clinic")],
          title="Drive time to nearest\nhospital or clinic (free-flow)", loc="lower right", fontsize=7, title_fontsize=8, framealpha=.9)
furniture(ax, "Network drive time to the nearest hospital or clinic", "Dijkstra shortest paths on the OSM road network, class-based speeds")
save(fig, "03_drive_time")

# 4 ---- E2SFCA on H3
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
hexes.plot(ax=ax, column="e2sfca", cmap="viridis", scheme="Quantiles", k=6, lw=0, legend=True,
           legend_kwds={"title": "E2SFCA score\n(facility-equivalents per 100k)", "loc": "lower right", "fontsize": 7, "title_fontsize": 7.5, "fmt": "{:.2f}"}, zorder=2)
hf.plot(ax=ax, color="white", edgecolor="k", markersize=8, lw=0.4, zorder=6)
furniture(ax, "Spatial accessibility index (E2SFCA) on H3 hexagons", "15-min drive catchment, Gaussian decay, H3 resolution 8")
save(fig, "04_e2sfca_h3")

# 5 ---- Gi* hot spots
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
hs_col = {"Hot spot 99%": "#b2182b", "Hot spot 95%": "#ef8a62", "Not significant": "#e0e0e0",
          "Cold spot 95%": "#67a9cf", "Cold spot 99%": "#2166ac"}
for k, c_ in hs_col.items():
    s = hexes[hexes.hotspot == k]
    if len(s):
        s.plot(ax=ax, color=c_, lw=0.1, ec="white", zorder=2)
ax.legend(handles=[Patch(fc=c_, label=f"{k} ({(hexes.hotspot==k).sum()})") for k, c_ in hs_col.items()],
          title="Getis-Ord Gi* of access-gap index", loc="lower right", fontsize=7, title_fontsize=8, framealpha=.9)
furniture(ax, "Hot spots of poor healthcare access", "Getis-Ord Gi*, 3 km distance band, FDR-corrected, H3 res 8")
save(fig, "05_hotspots_gi")

# 6 ---- district priority
fig, ax = plt.subplots(figsize=(6.6, 11.0))
base(ax)
dist.plot(ax=ax, column="pop_outside_2km", cmap="OrRd", ec="#666", lw=0.3, scheme="NaturalBreaks", k=5, legend=True,
          legend_kwds={"title": "People > 2 km from\nhospital/clinic", "loc": "lower right", "fontsize": 7, "title_fontsize": 7.5, "fmt": "{:,.0f}"}, zorder=2)
top = dist.nsmallest(10, "priority_rank")
top.boundary.plot(ax=ax, color="k", lw=1.0, zorder=4)
for _, r in top.iterrows():
    p = r.geometry.representative_point()
    ax.annotate(f"{r.priority_rank}. {r['name:en']}", (p.x, p.y),
                fontsize=6.5, ha="center", fontweight="bold" if r.priority_rank <= 3 else "normal",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=.8), zorder=8)
hf.plot(ax=ax, color="k", markersize=4, zorder=6)
furniture(ax, "Priority districts for new primary-care provision", "Top 10 OSM districts by composite priority score")
save(fig, "06_district_priority")

# 7 ---- charts
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2))
ax = axs[0]
for g, lab, c_ in [("hospital", "Hospitals", "#c0392b"), ("primary_or_hospital", "Hospitals + clinics", "#2471a3"),
                   ("pharmacy", "Pharmacies", "#27ae60")]:
    s = pop.sort_values(f"tt_{g}_min")
    ax.plot(s[f"tt_{g}_min"], 100 * s["pop"].cumsum() / s["pop"].sum(), label=lab, color=c_, lw=2)
for m in DRIVE_MINUTES:
    ax.axvline(m, color="#999", ls=":", lw=0.8)
ax.set_xlim(0, 40); ax.set_ylim(0, 100); ax.set_xlabel("Free-flow drive time (minutes)"); ax.set_ylabel("Cumulative % of population")
ax.set_title("Population reached vs. drive time", fontweight="bold", loc="left"); ax.legend(frameon=False); ax.grid(alpha=.3)
ax = axs[1]
sens = pd.read_csv(TAB / "sensitivity_analysis.csv")
s10 = sens[sens.threshold_min == 10].copy()
s10["label"] = s10.population_source.str.replace("ghsl_pop2020", "GHSL").str.replace("worldpop2020", "WorldPop").str.replace("meta_total2020", "Meta HRSL") + "\n" + s10.scenario
ax.barh(s10.label, s10.pct_covered, color=["#2471a3", "#5dade2", "#85c1e9", "#e67e22", "#c0392b"])
for i, v in enumerate(s10.pct_covered):
    ax.text(v + 1, i, f"{v:.1f}%", va="center", fontsize=8)
ax.set_xlim(0, 100); ax.invert_yaxis(); ax.set_xlabel("% of population within 10 min of a hospital/clinic")
ax.set_title("Sensitivity: population model & congestion", fontweight="bold", loc="left")
fig.tight_layout(); fig.savefig(FIG / "07_charts_coverage_sensitivity.png", dpi=220); plt.close(fig)
print("figures written to", FIG)
