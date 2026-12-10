# -*- coding: utf-8 -*-
# Arranges the page layout and exports the final PDF/PNG map (run in ArcMap Python window).
import arcpy, os
BASE = r"C:\Users\mafya\Desktop\Jeddah_Healthcare_GIS_Project\Course_Submission"
mxd = arcpy.mapping.MapDocument("CURRENT")
df = mxd.activeDataFrame
els = arcpy.mapping.ListLayoutElements(mxd)
print [(e.type, e.name) for e in els]
PW, PH = mxd.pageSize.width, mxd.pageSize.height
df.elementPositionX, df.elementPositionY, df.elementWidth, df.elementHeight = 0.35, 1.25, 5.0, 8.75
ext = df.extent
ext.XMin, ext.XMax, ext.YMin, ext.YMax = 492000, 548000, 2334000, 2446000
df.extent = ext
leg = arcpy.mapping.ListLayoutElements(mxd, "LEGEND_ELEMENT")[0]
leg.title = "Legend"
leg.elementPositionX, leg.elementPositionY = 5.5, 9.85 - leg.elementHeight
if leg.elementWidth > 2.75:
    leg.elementWidth = 2.75
na = arcpy.mapping.ListLayoutElements(mxd, "MAPSURROUND_ELEMENT")
for e in na:
    if "North" in e.name:
        e.elementHeight = 0.7
        e.elementPositionX, e.elementPositionY = 7.4, 1.35
    elif "Scale" in e.name:
        e.elementWidth = 2.2
        e.elementPositionX, e.elementPositionY = 5.5, 1.35
texts = arcpy.mapping.ListLayoutElements(mxd, "TEXT_ELEMENT")
print [t.text for t in texts]
title = ([t for t in texts if "title" in t.text.lower() or "Healthcare" in t.text] or texts)[0]
title.text = "Healthcare Facility Coverage in Jeddah"
title.fontSize = 20
title.elementPositionX = (PW - title.elementWidth) / 2.0
title.elementPositionY = 10.2
for t in texts:
    if t is not title:
        t.delete()
sub = title.clone("_sub")
sub.text = "Population living outside 1 km / 2 km of a hospital or clinic (Project 6 - GIS course)"
sub.fontSize = 10
sub.elementPositionX = (PW - sub.elementWidth) / 2.0
sub.elementPositionY = 10.0
stats = title.clone("_stats")
stats.text = ("Key results (GHSL 2020 population = 5.17 M)\n"
              "Hospitals + clinics mapped in OSM: 124\n"
              "Within 1 km: 2.12 M people (40.9%)\n"
              "Within 2 km: 3.45 M people (66.7%)\n"
              "Outside 2 km: 1.72 M people (33.3%)\n\n"
              "Top 3 priority districts\n(people outside 2 km)\n"
              "1. Al Harazat - 158,713\n"
              "2. Ar Rughamah - 99,667\n"
              "3. Industrial Area - 74,038")
stats.fontSize = 8.5
stats.elementPositionX, stats.elementPositionY = 5.5, 2.4
credit = title.clone("_credits")
credit.text = ("CRS: WGS 1984 UTM Zone 37N (EPSG:32637)   |   Author: Safwan Alghamdi (2340332), University of Jeddah   |   Date: December 2026\n"
               "Sources: OpenStreetMap contributors (ODbL 1.0) - health facilities, districts, roads; GHSL GHS-POP R2023A 2020, EC JRC (CC BY 4.0);\n"
               "geoBoundaries SAU ADM2 (CC BY-SA 2.0). Catchments are straight-line buffers; OSM facility inventory may be incomplete.")
credit.fontSize = 6.5
credit.elementPositionX, credit.elementPositionY = 0.35, 0.35
arcpy.RefreshActiveView()
mxd.saveACopy(os.path.join(BASE, "Jeddah_Healthcare_Coverage.mxd"))
arcpy.mapping.ExportToPDF(mxd, os.path.join(BASE, "Jeddah_Healthcare_Coverage_Map.pdf"), resolution=300)
arcpy.mapping.ExportToPNG(mxd, os.path.join(BASE, "Jeddah_Healthcare_Coverage_Map.png"), resolution=200)
print "exported"
