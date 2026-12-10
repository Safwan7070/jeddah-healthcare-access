# -*- coding: utf-8 -*-
"""
Jeddah Healthcare Facility Coverage - ArcMap 10.3 geoprocessing workflow (Project 6).
Run inside ArcMap: Geoprocessing > Python, then
    execfile(r"C:\\Users\\mafya\\Desktop\\Jeddah_Healthcare_GIS_Project\\Course_Submission\\build_course_project_arcmap.py")

Steps (matches the course How-To Guide, Project 6):
 1. Create Jeddah_GIS_Projects.gdb
 2. Project all source layers to WGS 84 / UTM zone 37N (EPSG:32637)
 3. Clip facilities and roads to the Jeddah ADM2 boundary
 4. Select hospitals + clinics, and hospitals only
 5. Buffer 1 km and 2 km (dissolved catchments)
 6. GHSL population raster -> points -> project -> clip
 7. Select population inside / outside catchments, summary table
 8. Spatial Join population to districts, % outside 2 km, rank districts
 9. Import the advanced (Python) network/E2SFCA/H3 results
"""
import arcpy, os, time

arcpy.env.overwriteOutput = True
arcpy.env.addOutputsToMap = False
BASE = r"C:\Users\mafya\Desktop\Jeddah_Healthcare_GIS_Project\Course_Submission"
SRC = os.path.join(BASE, "Source_Data")
RES = os.path.join(BASE, "Results_UTM37N")
GDB = os.path.join(BASE, "Jeddah_GIS_Projects.gdb")
LOG = os.path.join(BASE, "geoprocessing_log.txt")
UTM = arcpy.SpatialReference(32637)
P = lambda n: os.path.join(GDB, n)
log = open(LOG, "w")


def say(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line)
    log.write(line + "\n")
    log.flush()


if not arcpy.Exists(GDB):
    arcpy.CreateFileGDB_management(BASE, "Jeddah_GIS_Projects.gdb")
arcpy.env.workspace = GDB
say("1. geodatabase ready: " + GDB)

for shp, out in [("Jeddah_ADM2_geoBoundaries.shp", P("Jeddah_Boundary")),
                 ("OSM_health_facilities.shp", P("Health_Facilities_raw")),
                 ("OSM_districts.shp", P("Districts_raw")),
                 ("OSM_roads.shp", P("Roads_raw"))]:
    arcpy.Project_management(os.path.join(SRC, shp), out, UTM)
    say("2. Project %s -> %s (EPSG:32637)" % (shp, out))

arcpy.Clip_analysis(P("Health_Facilities_raw"), P("Jeddah_Boundary"), P("Health_Facilities"))
arcpy.Clip_analysis(P("Districts_raw"), P("Jeddah_Boundary"), P("Districts"))
arcpy.Clip_analysis(P("Roads_raw"), P("Jeddah_Boundary"), P("Roads"))
arcpy.Select_analysis(P("Roads"), P("Roads_Major"),
                      "highway IN ('motorway','trunk','primary','motorway_link','trunk_link')")
say("3. Clip to Jeddah boundary: facilities=%s, districts=%s, roads=%s" % (
    arcpy.GetCount_management(P("Health_Facilities"))[0], arcpy.GetCount_management(P("Districts"))[0],
    arcpy.GetCount_management(P("Roads"))[0]))

arcpy.Select_analysis(P("Health_Facilities"), P("Hospitals_Clinics"), "fac_type IN ('Hospital', 'Clinic / Primary care')")
arcpy.Select_analysis(P("Health_Facilities"), P("Hospitals"), "fac_type = 'Hospital'")
arcpy.Select_analysis(P("Health_Facilities"), P("Pharmacies"), "fac_type = 'Pharmacy'")
say("4. Select: hospitals+clinics=%s, hospitals=%s, pharmacies=%s" % (
    arcpy.GetCount_management(P("Hospitals_Clinics"))[0], arcpy.GetCount_management(P("Hospitals"))[0],
    arcpy.GetCount_management(P("Pharmacies"))[0]))

for d in (1000, 2000):
    arcpy.Buffer_analysis(P("Hospitals_Clinics"), P("Catchment_%dm" % d), "%d Meters" % d, "FULL", "ROUND", "ALL")
    say("5. Buffer %d m around hospitals+clinics, dissolve ALL -> Catchment_%dm" % (d, d))

arcpy.RasterToPoint_conversion(os.path.join(SRC, "GHSL_POP_2020_Jeddah.tif"), P("Pop_Points_wgs84"), "Value")
arcpy.Project_management(P("Pop_Points_wgs84"), P("Pop_Points_utm"), UTM)
arcpy.Clip_analysis(P("Pop_Points_utm"), P("Jeddah_Boundary"), P("Pop_Points"))
for fc in (P("Pop_Points_wgs84"), P("Pop_Points_utm")):
    arcpy.Delete_management(fc)
say("6. GHSL raster -> points -> UTM -> clip: %s populated cells" % arcpy.GetCount_management(P("Pop_Points"))[0])

POPF = "grid_code"
total = sum(r[0] for r in arcpy.da.SearchCursor(P("Pop_Points"), POPF))
arcpy.MakeFeatureLayer_management(P("Pop_Points"), "pop_lyr")
rows = []
for d in (1000, 2000):
    arcpy.SelectLayerByLocation_management("pop_lyr", "INTERSECT", P("Catchment_%dm" % d), "", "NEW_SELECTION")
    cov = sum(r[0] for r in arcpy.da.SearchCursor("pop_lyr", POPF))
    rows.append((d, total, cov, total - cov, 100.0 * cov / total))
    say("7. Within %d m: %.0f of %.0f people (%.1f%%)" % (d, cov, total, 100.0 * cov / total))
arcpy.SelectLayerByLocation_management("pop_lyr", "INTERSECT", P("Catchment_2000m"), "", "NEW_SELECTION", "INVERT")
arcpy.CopyFeatures_management("pop_lyr", P("Pop_Outside_2km"))
arcpy.SelectLayerByAttribute_management("pop_lyr", "CLEAR_SELECTION")

if arcpy.Exists(P("Coverage_Summary")):
    arcpy.Delete_management(P("Coverage_Summary"))
arcpy.CreateTable_management(GDB, "Coverage_Summary")
for f, t in [("Buffer_m", "LONG"), ("Pop_Total", "DOUBLE"), ("Pop_Covered", "DOUBLE"),
             ("Pop_Outside", "DOUBLE"), ("Pct_Covered", "DOUBLE")]:
    arcpy.AddField_management(P("Coverage_Summary"), f, t)
with arcpy.da.InsertCursor(P("Coverage_Summary"), ["Buffer_m", "Pop_Total", "Pop_Covered", "Pop_Outside", "Pct_Covered"]) as ic:
    for r in rows:
        ic.insertRow(r)


def sum_join(target, join, out, newname):
    fms = arcpy.FieldMappings()
    fms.addTable(target)
    fm = arcpy.FieldMap()
    fm.addInputField(join, POPF)
    fm.mergeRule = "Sum"
    of = fm.outputField
    of.name, of.aliasName, of.type = newname, newname, "Double"
    fm.outputField = of
    fms.addFieldMap(fm)
    arcpy.SpatialJoin_analysis(target, join, out, "JOIN_ONE_TO_ONE", "KEEP_ALL", fms, "CONTAINS")
    for f in ("Join_Count", "TARGET_FID"):
        if f in [x.name for x in arcpy.ListFields(out)]:
            arcpy.DeleteField_management(out, f)


sum_join(P("Districts"), P("Pop_Points"), P("tmp_d1"), "Pop_Total")
sum_join(P("tmp_d1"), P("Pop_Outside_2km"), P("Districts_Access"), "Pop_Out2km")
arcpy.Delete_management(P("tmp_d1"))
arcpy.AddField_management(P("Districts_Access"), "Pct_Out2km", "DOUBLE")
arcpy.AddField_management(P("Districts_Access"), "Rank_Out", "SHORT")
with arcpy.da.UpdateCursor(P("Districts_Access"), ["Pop_Total", "Pop_Out2km", "Pct_Out2km"]) as uc:
    for p, o, _ in uc:
        p = p or 0.0
        o = o or 0.0
        uc.updateRow([p, o, 100.0 * o / p if p > 0 else 0.0])
vals = sorted([(r[1] or 0.0, r[0]) for r in arcpy.da.SearchCursor(P("Districts_Access"), ["OID@", "Pop_Out2km"])], reverse=True)
rank = dict((oid, i + 1) for i, (v, oid) in enumerate(vals))
with arcpy.da.UpdateCursor(P("Districts_Access"), ["OID@", "Rank_Out"]) as uc:
    for oid, _ in uc:
        uc.updateRow([oid, rank[oid]])
top = [r for r in arcpy.da.SearchCursor(P("Districts_Access"), ["Rank_Out", "name_en", "Pop_Out2km", "Pct_Out2km"],
                                         sql_clause=(None, "ORDER BY Rank_Out"))][:5]
for r in top:
    say("8. District rank %d: %s - %.0f people outside 2 km (%.0f%%)" % r)

for shp, out in [("h3_res8_access.shp", "H3_Access_Index"), ("districts_priority.shp", "Districts_Priority_Advanced"),
                 ("buffer_hospital_2000m.shp", "Catchment_Hospitals_2000m")]:
    arcpy.FeatureClassToFeatureClass_conversion(os.path.join(RES, shp), GDB, out)
say("9. Imported advanced Python results (network drive time, E2SFCA, Gi* on H3)")
say("DONE")
log.close()
