"""Step 2 - Population surfaces clipped to Jeddah.

Primary surface (course brief): GHSL GHS-POP R2023A, epoch 2020, 3 arc-second (~90 m).
Sensitivity / equity surfaces:
  * WorldPop 2020 constrained (100 m)
  * Meta / CIESIN High Resolution Settlement Layer 2020 (30 m): total, elderly 60+, children <5,
    women of reproductive age 15-49.
Each raster is clipped to the governorate and written as GeoTIFF; a point table of populated
cells (cell centroid + people) is also produced for the vector accessibility steps.
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.mask import mask
from config import *

aoi = gpd.read_file(PROC / "jeddah.gpkg", layer="aoi_jeddah_adm2")
geom = [aoi.geometry.iloc[0].__geo_interface__]

SOURCES = {
    "ghsl_pop2020": f"/vsizip/{GHSL_POP_ZIP}/GHS_POP_E2020_GLOBE_R2023A_4326_3ss_V1_0_R7_C22.tif",
    "worldpop2020": str(WORLDPOP_TIF),
    "meta_total2020": f"/vsizip/{META_DIR}/sau_general_2020_geotiff.zip/sau_general_2020.tif",
    "meta_elderly60": f"/vsizip/{META_DIR}/sau_elderly_60_plus_2020_geotiff.zip/sau_elderly_60_plus_2020.tif",
    "meta_under5": f"/vsizip/{META_DIR}/sau_children_under_five_2020_geotiff.zip/sau_children_under_five_2020.tif",
    "meta_wra15_49": f"/vsizip/{META_DIR}/sau_women_of_reproductive_age_15_49_2020_geotiff.zip/sau_women_of_reproductive_age_15_49_2020.tif",
}

totals = {}
for name, src in SOURCES.items():
    with rasterio.open(src) as r:
        arr, tr = mask(r, geom, crop=True, nodata=np.nan if r.dtypes[0].startswith("float") else r.nodata, filled=True)
        a = arr[0].astype("float32")
        if r.nodata is not None and not np.isnan(r.nodata):
            a[a == r.nodata] = np.nan
        a[a < 0] = np.nan
        prof = r.profile.copy()
    prof.update(driver="GTiff", height=a.shape[0], width=a.shape[1], transform=tr, dtype="float32",
                nodata=np.nan, compress="deflate", count=1, tiled=True, blockxsize=256, blockysize=256)
    with rasterio.open(PROC / f"{name}_jeddah.tif", "w", **prof) as w:
        w.write(a, 1)
    totals[name] = float(np.nansum(a))
    print(f"{name}: {totals[name]:,.0f} people, grid {a.shape}, res {prof['transform'].a:.6f} deg")

pd.Series(totals, name="population").round(0).to_csv(TAB / "population_totals_by_source.csv")


def raster_to_points(tif, value_name):
    with rasterio.open(tif) as r:
        a = r.read(1)
        rows, cols = np.where(np.isfinite(a) & (a > 0))
        xs, ys = rasterio.transform.xy(r.transform, rows, cols)
    return gpd.GeoDataFrame({value_name: a[rows, cols]},
                            geometry=gpd.points_from_xy(xs, ys), crs=CRS_GEO)


# Population demand points (GHSL ~90 m cells) - used for buffers, network and 2SFCA
pts = raster_to_points(PROC / "ghsl_pop2020_jeddah.tif", "pop")
pts["cell_id"] = range(len(pts))
pts.to_file(PROC / "jeddah.gpkg", layer="pop_points_ghsl", driver="GPKG")
print("GHSL populated cells:", len(pts))
