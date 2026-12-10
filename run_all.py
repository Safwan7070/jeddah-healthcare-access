"""Run the full pipeline: python run_all.py [--download]"""
import runpy, sys, pathlib
SRC = pathlib.Path(__file__).parent / "src"
sys.path.insert(0, str(SRC))
steps = (["s00_download_data"] if "--download" in sys.argv else []) + [
    "s01_prepare_aoi_osm", "s02_population", "s03_accessibility", "s04_h3_districts_hotspots",
    "s05_maps_figures", "s06_export_gis", "s07_webmap"]
for s in steps:
    print(f"\n=== {s} ===")
    runpy.run_path(str(SRC / f"{s}.py"), run_name="__main__")
