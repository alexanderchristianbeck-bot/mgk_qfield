# -*- coding: utf-8 -*-
"""Shared, native QGIS helpers for batches 03–07.

Scripts are run in order via runpy; this module never opens or changes the
active GUI project. Work on the saved project, then open it after batch 07.
"""
from pathlib import Path
import os
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from qgis.core import Qgis, QgsProject, QgsVectorLayer, QgsWkbTypes

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "mgk_v3.gpkg"
PROJECT = ROOT / "mgk_v3.qgz"
TABLES = ("video_transect", "ref_choice", "ref_taxon")

# field -> (reference domain, multiple values)
CHOICE_FIELDS = {
    "transponder_code": ("transponder", False),
    "position_source_code": ("position_source", False),
    "position_accuracy_code": ("position_accuracy", False),
    "major_type_code": ("major_type", False),
    "substrate_stability_code": ("substrate_stability", False),
    "light_availability_code": ("light_availability", False),
    "exposure_code": ("exposure", False),
    "fine_material_code": ("fine_material", False),
    "substrate_codes": ("substrate", True),
    "biological_cover_code": ("biological_cover", False),
    "megafauna_density_code": ("megafauna_density", False),
    "fish_abundance_code": ("fish_abundance", False),
    "ecosystem_function_codes": ("ecosystem_function", True),
    "red_listed_presence_code": ("red_listed_presence", False),
    "heterogeneity_code": ("heterogeneity", False),
    "dominant_group_code": ("taxon_group", False),
    "secondary_group_code": ("taxon_group", False),
    **{f"impact_{x}_code": ("impact_severity", False) for x in (
        "litter", "lost_gear", "manmade_objects", "trawlmarks", "eutrophication", "invasive_species"
    )},
}
TAXON_FIELDS = ("dominant_taxon_code", "secondary_taxon_code")
REUSE_FIELDS = ("vessel_name", "region_name", "cruise_number", "rov_name",
                "transponder_code", "transponder_other", "laser_distance_cm",
                "position_source_code")
# The two selected multi-value fields use QGIS's native text representation:
# {"code1","code2"} or {code1,code2}. Codes contain only letters, underscores and digits.
def selected_codes(field):
    return ("""string_to_array(replace(replace(replace(coalesce("FIELD", ''), '{', ''), '}', ''), '"', ''), ',')"""
            .replace("FIELD", field))

def field_index(layer, name):
    idx = layer.fields().indexFromName(name)
    if idx < 0:
        raise RuntimeError(f"Missing field {layer.name()}.{name}")
    return idx

def guard_active_project():
    active = QgsProject.instance()
    if active.fileName() and Path(active.fileName()).resolve() == PROJECT.resolve():
        raise RuntimeError("Close mgk_v3.qgz in QGIS (Project > New) before running this batch. "
                           "The script updates the saved file, not the active GUI project.")

def get_layers(project):
    result = {}
    for table in TABLES:
        layers = project.mapLayersByName(table)
        if len(layers) != 1:
            raise RuntimeError(f"Expected exactly one project layer named {table}")
        layer = layers[0]
        if not layer.isValid() or not isinstance(layer, QgsVectorLayer):
            raise RuntimeError(f"Invalid vector layer: {table}")
        source_path = Path(layer.source().split("|", 1)[0]).resolve()
        if source_path != DATABASE.resolve():
            raise RuntimeError(f"{table} points to a different database: {source_path}")
        if layer.primaryKeyAttributes() != [field_index(layer, "fid")]:
            raise RuntimeError(f"Expected integer fid primary key: {table}")
        result[table] = layer
    line = result["video_transect"]
    if line.wkbType() != QgsWkbTypes.LineString or line.crs().authid() != "EPSG:4326":
        raise RuntimeError("Wrong video_transect geometry or CRS")
    return result

def read_project():
    guard_active_project()
    if not PROJECT.is_file():
        raise FileNotFoundError(f"Run batch 03 first: {PROJECT}")
    p = QgsProject()
    if not p.read(str(PROJECT)):
        raise RuntimeError(f"Cannot read project: {PROJECT}")
    get_layers(p)
    return p

def save_project(p, *, new=False):
    # Save into a temporary QGZ in the same parent so relative paths stay
    # valid. Replace the previous stage only after QGIS reports success.
    if new and PROJECT.exists():
        raise FileExistsError(f"Refusing to overwrite {PROJECT}")
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    handle, filename = tempfile.mkstemp(prefix="mgk_v3_build_", suffix=".qgz", dir=ROOT)
    os.close(handle)
    tmp = Path(filename)
    tmp.unlink()  # QGIS should create the zip itself
    previous_cwd = Path.cwd()
    try:
        # Some QGIS/GDAL builds resolve OGR sources against the process CWD
        # while serializing. Write beside the GeoPackage, then restore CWD.
        os.chdir(ROOT)
        p.setFileName(str(tmp))
        if not p.write() or not tmp.is_file() or tmp.stat().st_size == 0:
            raise RuntimeError("QGIS project write failed")
        with zipfile.ZipFile(tmp) as z:
            qgs = next(n for n in z.namelist() if n.endswith(".qgs"))
            xml = ET.fromstring(z.read(qgs))
            for node in xml.findall("./projectlayers/maplayer"):
                name = node.findtext("layername")
                source = node.findtext("datasource", "").replace("\\", "/")
                if name in TABLES and source != f"./{DATABASE.name}|layername={name}":
                    raise RuntimeError(f"Non-portable project layer source: {name}: {source}")
        if new:
            os.link(tmp, PROJECT)
        else:
            os.replace(tmp, PROJECT)
        p.setFileName(str(PROJECT))
    finally:
        os.chdir(previous_cwd)
        for path in (tmp, Path(str(tmp) + "~")):
            if path.exists():
                path.unlink()

def mark(p, batch):
    p.writeEntry("MGK", f"/batch_{batch:02d}", True)

def require(p, batch):
    if not p.readBoolEntry("MGK", f"/batch_{batch:02d}", False)[0]:
        raise RuntimeError(f"Run batch {batch:02d} first")
