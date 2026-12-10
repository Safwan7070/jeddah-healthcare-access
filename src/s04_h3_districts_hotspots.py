"""Step 4 - Aggregation, priority ranking, spatial statistics and sensitivity.

* H3 (res 8) hexagon grid: population, vulnerable groups, drive time, E2SFCA score.
* Access-gap index per hexagon and per OSM district (admin_level 10).
* Getis-Ord Gi* hot-spot analysis of the access gap on the H3 grid (Queen contiguity).
* Sensitivity: coverage recomputed with WorldPop and Meta HRSL population surfaces and with a
  peak-hour congestion factor.
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import h3
import rasterio
from shapely.geometry import Polygon
from config import *

GPKG = PROC / "jeddah.gpkg"
pop = gpd.read_file(GPKG, layer="pop_access").to_crs(CRS_GEO)
districts = gpd.read_file(GPKG, layer="osm_districts")
districts = districts[districts.admin_level == "10"].reset_index(drop=True)
aoi = gpd.read_file(GPKG, layer="aoi_jeddah_adm2")


def sample(tif, pts):
    with rasterio.open(tif) as r:
        return np.array([v[0] for v in r.sample(zip(pts.geometry.x, pts.geometry.y))])


# --- demographic layers aggregated on to the GHSL cells via the H3 grid
pop["h3"] = [h3.latlng_to_cell(y, x, H3_RES) for x, y in zip(pop.geometry.x, pop.geometry.y)]


def raster_to_h3(tif):
    with rasterio.open(tif) as r:
        a = r.read(1)
        rows, cols = np.where(np.isfinite(a) & (a > 0))
        xs, ys = rasterio.transform.xy(r.transform, rows, cols)
    df = pd.DataFrame({"v": a[rows, cols], "x": xs, "y": ys})
    df["h3"] = [h3.latlng_to_cell(y, x, H3_RES) for x, y in zip(df.x, df.y)]
    return df.groupby("h3").v.sum()


extra = {k: raster_to_h3(PROC / f"{k}_jeddah.tif") for k in
         ["meta_total2020", "meta_elderly60", "meta_under5", "meta_wra15_49", "worldpop2020"]}


def wavg(g, col):
    w = g["pop"]
    return np.average(g[col], weights=w) if w.sum() > 0 else np.nan


agg = pop.groupby("h3").apply(lambda g: pd.Series({
    "pop": g["pop"].sum(),
    "tt_hosp": wavg(g, "tt_hospital_min"),
    "tt_phc": wavg(g, "tt_primary_or_hospital_min"),
    "dist_hosp_km": wavg(g, "dist_hospital_m") / 1000,
    "e2sfca": wavg(g, "e2sfca"),
}), include_groups=False)
for k, s in extra.items():
    agg[k] = s.reindex(agg.index).fillna(0)
agg = agg[agg["pop"] >= 100]  # urban/settled hexagons only (drops modelled desert noise)
agg["share_elderly"] = np.where(agg.meta_total2020 > 0, agg.meta_elderly60 / agg.meta_total2020, np.nan)
agg["share_under5"] = np.where(agg.meta_total2020 > 0, agg.meta_under5 / agg.meta_total2020, np.nan)


# Access-gap index (0-100): drive time to hospital/clinic (60%) and low E2SFCA (40%).
# NOTE: the Meta demographic rasters are the total surface multiplied by near-constant national
# age/sex ratios (elderly ~5%, under-5 ~8% everywhere), so a "vulnerable share" adds no spatial
# signal; vulnerable groups are therefore reported as counts, not used in the index.
def mm(s):
    s = s.clip(s.quantile(0.01), s.quantile(0.99))
    return (s - s.min()) / (s.max() - s.min())


agg["gap_index"] = 100 * (0.6 * mm(agg.tt_phc) + 0.4 * (1 - mm(agg.e2sfca)))
agg["priority_score"] = agg.gap_index * np.log1p(agg["pop"])  # weight by how many people are affected
hexes = gpd.GeoDataFrame(agg.reset_index(), geometry=[
    Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in agg.index], crs=CRS_GEO)

# --- Getis-Ord Gi* on gap index (fixed 3 km distance band)
# fixed distance band of 3 km between hexagon centroids (~26 neighbours on average).
# Gi* computed analytically (Ord & Getis 1995) with self-inclusion; p-values corrected for
# multiple testing with the Benjamini-Hochberg false discovery rate.
from scipy.stats import norm
from scipy.spatial import cKDTree as _KD
cent = hexes.to_crs(CRS_UTM).centroid
xy = np.c_[cent.x, cent.y]
x = hexes.gap_index.values.astype(float)
n = len(x); xb = x.mean(); s_ = np.sqrt((x ** 2).mean() - xb ** 2)
pairs = _KD(xy).query_ball_point(xy, r=3000)  # includes self -> Gi*
wsum = np.array([len(p) for p in pairs], float)
lag = np.array([x[p].sum() for p in pairs])
z = (lag - xb * wsum) / (s_ * np.sqrt((n * wsum - wsum ** 2) / (n - 1)))
p = 2 * (1 - norm.cdf(np.abs(z)))
order = np.argsort(p); ranked = p[order] * n / (np.arange(n) + 1)
q = np.minimum.accumulate(ranked[::-1])[::-1]; p_fdr = np.empty(n); p_fdr[order] = np.minimum(q, 1)
hexes["gi_z"] = z
hexes["gi_p_fdr"] = p_fdr
hexes["hotspot"] = np.select(
    [(z > 0) & (p_fdr < 0.01), (z > 0) & (p_fdr < 0.05), (z < 0) & (p_fdr < 0.01), (z < 0) & (p_fdr < 0.05)],
    ["Hot spot 99%", "Hot spot 95%", "Cold spot 99%", "Cold spot 95%"], "Not significant")
hexes.to_file(GPKG, layer="h3_access", driver="GPKG")
hexes.drop(columns="geometry").to_csv(TAB / "h3_access_res8.csv", index=False)
print(hexes.hotspot.value_counts())

# --- districts
pu = pop.to_crs(CRS_UTM)
du = districts.to_crs(CRS_UTM)[["name", "name:en", "geometry"]]
j = gpd.sjoin(pu, du, predicate="within", how="inner")
j["out2km"] = np.where(j.dist_primary_or_hospital_m > 2000, j["pop"], 0)
j["out10min"] = np.where(j.tt_primary_or_hospital_min > 10, j["pop"], 0)
d = j.groupby("index_right").apply(lambda g: pd.Series({
    "pop": g["pop"].sum(), "pop_outside_2km": g.out2km.sum(), "pop_over_10min": g.out10min.sum(),
    "mean_tt_min": wavg(g, "tt_primary_or_hospital_min"), "e2sfca": wavg(g, "e2sfca")}), include_groups=False)
hx = gpd.sjoin(hexes.to_crs(CRS_UTM)[["gap_index", "meta_elderly60", "meta_under5", "geometry"]].assign(
    geometry=lambda x: x.centroid), du, predicate="within")
d = d.join(hx.groupby("index_right")[["meta_elderly60", "meta_under5"]].sum())
d = d.join(hx.groupby("index_right").gap_index.mean().rename("mean_gap_index"))
dist = du.join(d, how="inner")
dist["pct_outside_2km"] = 100 * dist.pop_outside_2km / dist["pop"]
dist["pct_over_10min"] = 100 * dist.pop_over_10min / dist["pop"]
# rank: people outside 2 km catchment (course criterion) and composite gap
dist["rank_pop_outside"] = dist.pop_outside_2km.rank(ascending=False, method="min")
dist["priority"] = mm(dist.pop_outside_2km) * 0.5 + mm(dist.mean_gap_index.fillna(0)) * 0.3 + mm(dist.pct_over_10min) * 0.2
dist["priority_rank"] = dist.priority.rank(ascending=False, method="min").astype(int)
dist = dist.sort_values("priority_rank")
dist.to_crs(CRS_GEO).to_file(GPKG, layer="districts_access", driver="GPKG")
cols = ["priority_rank", "name", "name:en", "pop", "pop_outside_2km", "pct_outside_2km", "pop_over_10min",
        "mean_tt_min", "e2sfca", "meta_elderly60", "meta_under5", "mean_gap_index"]
dist[cols].round(1).to_csv(TAB / "district_priority_ranking.csv", index=False, encoding="utf-8-sig")
print(dist[cols].head(10).round(1).to_string())

# --- sensitivity analysis
rows = []
TT = "tt_primary_or_hospital_min"
from scipy.spatial import cKDTree
hx_tt = hexes.set_index("h3").tt_phc
ref = np.array([h3.cell_to_latlng(c) for c in hx_tt.index])
tree = cKDTree(ref)
for src in ["ghsl_pop2020", "worldpop2020", "meta_total2020"]:
    hx_pop = agg["pop"] if src == "ghsl_pop2020" else extra[src]  # each source on its own hexes
    # drive time of the hexagon = GHSL-based value, or nearest GHSL hexagon if the source
    # places people where GHSL has none
    _, i = tree.query(np.array([h3.cell_to_latlng(c) for c in hx_pop.index]))
    tt = pd.Series(hx_tt.reindex(hx_pop.index).values, index=hx_pop.index).fillna(
        pd.Series(hx_tt.values[i], index=hx_pop.index))
    tot = hx_pop.sum()
    for m in (10, 15):
        rows.append({"population_source": src, "scenario": "free-flow", "threshold_min": m,
                     "pct_covered": round(100 * hx_pop[tt <= m].sum() / tot, 1)})
for f in (1.5, 2.0):
    for m in (10, 15):
        cov = pop.loc[pop[TT] * f <= m, "pop"].sum() / pop["pop"].sum()
        rows.append({"population_source": "ghsl_pop2020", "scenario": f"peak x{f}", "threshold_min": m,
                     "pct_covered": round(100 * cov, 1)})
sens = pd.DataFrame(rows)
sens.to_csv(TAB / "sensitivity_analysis.csv", index=False)
print(sens.to_string())

# population-weighted summary
summ = {
    "total_population_ghsl": pop["pop"].sum(),
    "pop_weighted_median_tt_hospital_min": float(np.interp(0.5, np.cumsum(pop.sort_values("tt_hospital_min")["pop"]) / pop["pop"].sum(), pop.sort_values("tt_hospital_min").tt_hospital_min)),
    "pop_weighted_mean_tt_hospital_min": wavg(pop, "tt_hospital_min"),
    "pop_weighted_mean_tt_primary_or_hospital_min": wavg(pop, TT),
    "elderly_60plus_in_gap_hexes(tt>10)": hexes.loc[hexes.tt_phc > 10, "meta_elderly60"].sum(),
    "under5_in_gap_hexes(tt>10)": hexes.loc[hexes.tt_phc > 10, "meta_under5"].sum(),
    "n_hot_spot_hexes": int(hexes.hotspot.str.startswith("Hot").sum()),
}
pd.Series(summ).round(2).to_csv(TAB / "headline_metrics.csv", header=["value"])
print(pd.Series(summ).round(2))
