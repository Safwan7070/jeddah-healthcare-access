"""Step 3 - Healthcare accessibility.

A. Euclidean buffers (course method): 1 km and 2 km around each facility group; population
   inside / outside the dissolved catchments.
B. Network travel time: OSM roads -> weighted directed graph (speed by road class),
   multi-source Dijkstra from facilities -> drive time from every populated cell to the
   nearest facility; 5/10/15-minute service areas.
C. Enhanced Two-Step Floating Catchment Area (E2SFCA, Luo & Qi 2009) with a Gaussian
   distance-decay over a 15-minute drive catchment -> facilities per 100,000 reachable people.
"""
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import networkx as nx
from scipy.spatial import cKDTree
from config import *

GPKG = PROC / "jeddah.gpkg"
aoi = gpd.read_file(GPKG, layer="aoi_jeddah_adm2").to_crs(CRS_UTM)
fac = gpd.read_file(GPKG, layer="health_facilities").to_crs(CRS_UTM)
pop = gpd.read_file(GPKG, layer="pop_points_ghsl").to_crs(CRS_UTM)
roads = gpd.read_file(GPKG, layer="osm_roads").to_crs(CRS_UTM)
TOTAL = pop["pop"].sum()

GROUPS = {
    "hospital": fac.facility_type.eq("Hospital"),
    "primary_or_hospital": fac.facility_type.isin(["Hospital", "Clinic / Primary care"]),
    "any_medical": fac.facility_type.isin(["Hospital", "Clinic / Primary care", "Dentist", "Other health service"]),
    "pharmacy": fac.facility_type.eq("Pharmacy"),
}

# ---------------------------------------------------------------- A. buffers
rows = []
pxy = np.c_[pop.geometry.x, pop.geometry.y]
for g, m in GROUPS.items():
    f = fac[m]
    tree = cKDTree(np.c_[f.geometry.x, f.geometry.y])
    d, _ = tree.query(pxy)
    pop[f"dist_{g}_m"] = d
    for dist in BUFFER_DISTANCES:
        cov = pop.loc[d <= dist, "pop"].sum()
        rows.append({"facility_group": g, "n_facilities": int(m.sum()), "method": "Euclidean buffer",
                     "threshold": f"{dist/1000:.0f} km", "pop_covered": cov, "pop_outside": TOTAL - cov,
                     "pct_covered": 100 * cov / TOTAL})
        buf = f.buffer(dist).union_all()
        gpd.GeoDataFrame({"group": [g], "dist_m": [dist]}, geometry=[buf], crs=CRS_UTM) \
            .to_file(GPKG, layer=f"buffer_{g}_{dist}m", driver="GPKG")

# ---------------------------------------------------------------- B. network
SPEED = {"motorway": 90, "motorway_link": 50, "trunk": 70, "trunk_link": 40, "primary": 50,
         "primary_link": 35, "secondary": 40, "secondary_link": 30, "tertiary": 35,
         "tertiary_link": 25, "unclassified": 25, "residential": 20, "living_street": 10, "road": 25}
G = nx.DiGraph()
coord_id = {}


def nid(xy):
    k = (round(xy[0], 1), round(xy[1], 1))
    if k not in coord_id:
        coord_id[k] = len(coord_id)
    return coord_id[k]


for r in roads.itertuples():
    geoms = getattr(r.geometry, "geoms", [r.geometry])
    v = SPEED.get(r.highway, 25) / 3.6
    oneway = str(r.oneway) in ("yes", "1", "true")
    for line in geoms:
        cs = list(line.coords)
        for a, b in zip(cs[:-1], cs[1:]):
            L = math.dist(a, b)
            if L == 0:
                continue
            u, w = nid(a), nid(b)
            t = L / v / 60  # minutes
            if not G.has_edge(u, w) or G[u][w]["t"] > t:
                G.add_edge(u, w, t=t, length=L)
            if not oneway and (not G.has_edge(w, u) or G[w][u]["t"] > t):
                G.add_edge(w, u, t=t, length=L)

# keep the largest weakly connected component (topology check)
comps = sorted(nx.weakly_connected_components(G), key=len, reverse=True)
n_all = G.number_of_nodes()
G = G.subgraph(comps[0]).copy()
# snap only to the largest STRONGLY connected component so every origin can reach every
# destination (one-way dead ends created by clipping would otherwise give 'unreachable' cells)
G = G.subgraph(max(nx.strongly_connected_components(G), key=len)).copy()
print(f"road graph: {n_all} nodes, {len(comps)} weak components -> strongly connected core {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
xy_of = {v: k for k, v in coord_id.items()}
nodes = np.array(list(G.nodes))
ntree = cKDTree(np.array([xy_of[n] for n in nodes]))

ACCESS_KMH = 10  # off-network connector speed (walk/drive in parking lots, alleys)


def snap(gdf):
    d, i = ntree.query(np.c_[gdf.geometry.x, gdf.geometry.y])
    return nodes[i], d


pop["node"], pop["snap_m"] = snap(pop)
fac["node"], fac["snap_m"] = snap(fac)
pop["snap_min"] = pop.snap_m / (ACCESS_KMH / 3.6) / 60
fac["snap_min"] = fac.snap_m / (ACCESS_KMH / 3.6) / 60
Grev = G.reverse(copy=False)  # travel FROM home TO facility == reverse search from facilities

for g, m in GROUPS.items():
    f = fac[m]
    src = {}
    for n, s in zip(f.node, f.snap_min):
        src[n] = min(src.get(n, 1e9), s)
    # multi-source Dijkstra with initial offsets via a virtual super-source
    H = Grev.copy()
    H.add_node("S")
    for n, s in src.items():
        H.add_edge("S", n, t=s)
    tt = nx.single_source_dijkstra_path_length(H, "S", weight="t")
    pop[f"tt_{g}_min"] = pop.node.map(tt).astype(float) + pop.snap_min
    for mins in DRIVE_MINUTES:
        cov = pop.loc[pop[f"tt_{g}_min"] <= mins, "pop"].sum()
        rows.append({"facility_group": g, "n_facilities": int(m.sum()), "method": "Network drive time",
                     "threshold": f"{mins} min", "pop_covered": cov, "pop_outside": TOTAL - cov,
                     "pct_covered": 100 * cov / TOTAL})

cov = pd.DataFrame(rows)
cov[["pop_covered", "pop_outside"]] = cov[["pop_covered", "pop_outside"]].round(0)
cov["pct_covered"] = cov.pct_covered.round(1)
cov.to_csv(TAB / "coverage_summary.csv", index=False)
print(cov.to_string())

# ---------------------------------------------------------------- C. E2SFCA (hospitals + clinics)
D0 = 15.0  # catchment (minutes)


def gauss(t, d0=D0, beta=0.5):
    # Gaussian decay normalised to 1 at t=0 and ~0.01 at d0 (Dai 2010 style)
    w = (np.exp(-0.5 * (t / (d0 / 3)) ** 2) - math.exp(-4.5)) / (1 - math.exp(-4.5))
    return np.where(t <= d0, w, 0.0)


node_pop = pop.groupby("node")["pop"].sum()
supply_mask = GROUPS["primary_or_hospital"]
sf = fac[supply_mask].copy()
sf["supply"] = np.where(sf.facility_type == "Hospital", 1.0, 0.5)  # clinic = half a hospital (assumption)
R = {}
reach = {}
for fid, n, s0, sup in zip(sf.fac_id, sf.node, sf.snap_min, sf.supply):
    d = nx.single_source_dijkstra_path_length(Grev, n, cutoff=D0, weight="t")
    reach[fid] = d
    idx = node_pop.index.intersection(list(d.keys()))
    t = np.array([d[i] for i in idx]) + s0
    demand = (node_pop.loc[idx].values * gauss(t)).sum()
    R[fid] = sup / demand * 1e5 if demand > 0 else 0.0
sf["R_per100k"] = sf.fac_id.map(R)
A = pd.Series(0.0, index=node_pop.index)
for fid, d in reach.items():
    idx = node_pop.index.intersection(list(d.keys()))
    s0 = sf.loc[sf.fac_id == fid, "snap_min"].iloc[0]
    t = np.array([d[i] for i in idx]) + s0
    A.loc[idx] += R[fid] * gauss(t)
pop["e2sfca"] = pop.node.map(A).fillna(0.0)
sf.drop(columns=["node"]).to_file(GPKG, layer="supply_e2sfca", driver="GPKG")

pop.to_file(GPKG, layer="pop_access", driver="GPKG")
print("saved pop_access with", len(pop), "cells; median hospital drive time:",
      round(float(pop["tt_hospital_min"].median()), 1), "min")
