# -*- coding: utf-8 -*-
# Adds the project layers to the current ArcMap document in drawing order and sets the
# data frame to WGS 84 / UTM 37N.  Symbology/layout are finished in the GUI.
import arcpy, os
BASE = r"C:\Users\mafya\Desktop\Jeddah_Healthcare_GIS_Project\Course_Submission"
GDB = os.path.join(BASE, "Jeddah_GIS_Projects.gdb")
mxd = arcpy.mapping.MapDocument("CURRENT")
df = mxd.activeDataFrame
for l in arcpy.mapping.ListLayers(mxd):
    arcpy.mapping.RemoveLayer(df, l)
df.spatialReference = arcpy.SpatialReference(32637)
df.name = "Jeddah Healthcare Coverage"
order = [("Jeddah_Boundary", "Jeddah Governorate boundary", 0),
         ("Districts_Access", "Population > 2 km from hospital/clinic (by district)", 0),
         ("Catchment_2000m", "2 km catchment", 55),
         ("Catchment_1000m", "1 km catchment", 45),
         ("Roads_Major", "Major roads", 0),
         ("Pharmacies", "Pharmacies", 0),
         ("Hospitals_Clinics", "Clinics / primary care", 0),
         ("Hospitals", "Hospitals", 0)]
for fc, name, tr in order:
    lyr = arcpy.mapping.Layer(os.path.join(GDB, fc))
    lyr.name = name
    arcpy.mapping.AddLayer(df, lyr, "TOP")
    if tr:
        arcpy.mapping.ListLayers(mxd, name, df)[0].transparency = tr
ph = arcpy.mapping.ListLayers(mxd, "Clinics / primary care", df)[0]
ph.definitionQuery = "fac_type = 'Clinic / Primary care'"
ph2 = arcpy.mapping.ListLayers(mxd, "Pharmacies", df)[0]
ph2.visible = False
ext = arcpy.mapping.ListLayers(mxd, "Population > 2 km from hospital/clinic (by district)", df)[0].getExtent()
df.extent = ext
mxd.author = "Safwan Alghamdi"
mxd.title = "Healthcare Facility Coverage in Jeddah"
mxd.saveACopy(os.path.join(BASE, "Jeddah_Healthcare_Coverage.mxd"))
print("layers added; saved copy")
