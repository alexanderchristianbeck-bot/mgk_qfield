"""
Marine Grunnkart QField v1 - project builder, QGIS 3.x.

Run in the QGIS Python Console:
    import runpy
    runpy.run_path("<project_directory>/build_mgk_qfield_v1.py", run_name="__main__")

Does not modify GeoPackage. Saves .qgz only after all configuration succeeds.
"""
from pathlib import Path
from datetime import datetime
import os
import shutil
import sqlite3
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem,
    QgsEditorWidgetSetup, QgsRelation, QgsEditFormConfig,
    QgsAttributeEditorContainer, QgsAttributeEditorField,
    QgsDefaultValue
)

ROOT = Path.home().joinpath('Documents', 'data', 'Marine_Grunnkart', 'mgk_qfield', 'marine_grunnkart_qfield')
GPKG = ROOT / "mgk_qfield_v1.gpkg"
PROJECT = ROOT / "mgk_qfield_v1.qgz"
TEMP = ROOT / "mgk_qfield_v1_pending.qgz"

SPATIAL = ("station_point", "video_line")
CORE = ("survey", "line_classification", "line_sample",
        "line_substrate", "line_ecosystem_function", "line_impact",
        "line_attachment")
REFERENCES = (
    "ref_vessel", "ref_region", "ref_rov", "ref_transponder",
    "ref_position_source", "ref_position_accuracy", "ref_nin_major_type",
    "ref_exposure", "ref_fine_material", "ref_substrate",
    "ref_biological_cover", "ref_megafauna_density", "ref_fish_abundance",
    "ref_ecosystem_function", "ref_heterogeneity", "ref_taxon",
    "ref_impact_type", "ref_impact_severity"
)
OPTIONAL = ("ref_alias", "migration_issue", "kobo_raw")

# All expected field names are verified against the supplied v1 GeoPackage.
LOOKUPS = {
    "survey": {"vessel_code": "ref_vessel", "region_code": "ref_region"},
    "video_line": {
        "rov_code": "ref_rov", "transponder_code": "ref_transponder",
        "position_source_code": "ref_position_source",
        "position_accuracy_code": "ref_position_accuracy"},
    "line_classification": {
        "major_type_1": "ref_nin_major_type",
        "major_type_2": "ref_nin_major_type",
        "major_type_3": "ref_nin_major_type",
        "exposure_code": "ref_exposure",
        "fine_material_code": "ref_fine_material",
        "biological_cover_code": "ref_biological_cover",
        "megafauna_density_code": "ref_megafauna_density",
        "fish_abundance_code": "ref_fish_abundance",
        "heterogeneity_code": "ref_heterogeneity",
        "dominant_taxon_code": "ref_taxon",
        "secondary_taxon_code": "ref_taxon"},
    "line_substrate": {"code": "ref_substrate"},
    "line_ecosystem_function": {"code": "ref_ecosystem_function"},
    "line_impact": {
        "impact_code": "ref_impact_type",
        "severity_code": "ref_impact_severity"}
}
RELATIONS = (
    ("survey", "survey_uuid", "video_line", "survey_uuid"),
    ("video_line", "line_uuid", "line_classification", "line_uuid"),
    ("video_line", "line_uuid", "line_sample", "line_uuid"),
    ("video_line", "line_uuid", "line_substrate", "line_uuid"),
    ("video_line", "line_uuid", "line_ecosystem_function", "line_uuid"),
    ("video_line", "line_uuid", "line_impact", "line_uuid"),
    ("video_line", "line_uuid", "line_attachment", "line_uuid")
)
VIDEO_TABS = (
    ("Station", ("station_id", "survey_uuid", "p_number", "attempt_number",
                 "toktlogger_event", "rov_code", "transponder_code",
                 "laser_distance_cm"), ()),
    ("Position", ("start_datetime", "end_datetime", "start_lat", "start_lon",
                  "end_lat", "end_lon", "start_depth_m", "end_depth_m",
                  "start_accuracy_m", "end_accuracy_m",
                  "position_source_code", "position_accuracy_code"), ()),
    ("NiN classification", ("classification_version",),
     ("line_classification",)),
    ("Samples", (), ("line_sample",)),
    ("Ecosystem", (), ("line_substrate", "line_ecosystem_function")),
    ("Human impact", (), ("line_impact",)),
    ("Media and comments", ("technical_assessment", "general_comments",
                            "record_status"), ("line_attachment",))
)
CLASS_TABS = (
    ("NiN", ("major_type_1", "major_type_2", "major_type_3",
             "exposure_code", "fine_material_code"), ()),
    ("Structure", ("biological_cover_code", "megafauna_density_code",
                   "fish_abundance_code", "red_listed_species",
                   "heterogeneity_code"), ()),
    ("Composition", ("dominant_taxon_code", "dominant_taxon_percent",
                     "secondary_taxon_code", "other_taxon_text",
                     "other_secondary_taxon_text", "ecosystem_comments"), ())
)

def preflight():
    if not GPKG.is_file():
        raise FileNotFoundError(str(GPKG))
    db = sqlite3.connect("file:" + GPKG.as_posix() + "?mode=ro", uri=True)
    try:
        integrity = db.execute("PRAGMA quick_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError("GeoPackage integrity check: " + integrity)
        tables = {
            row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        required = set(SPATIAL + CORE + REFERENCES)
        absent = sorted(required - tables)
        if absent:
            raise RuntimeError("Missing GeoPackage tables: " + ", ".join(absent))
        cols = {
            table: {row[1] for row in db.execute(
                'PRAGMA table_info("' + table + '")')}
            for table in required}
        missing = []
        for table, fields in LOOKUPS.items():
            for field in fields:
                if field not in cols[table]:
                    missing.append(table + "." + field)
        for parent, pk, child, ck in RELATIONS:
            for table, field in ((parent, pk), (child, ck)):
                if field not in cols[table]:
                    missing.append(table + "." + field)
        for table, tabs in (("video_line", VIDEO_TABS),
                            ("line_classification", CLASS_TABS)):
            for _, fields, _ in tabs:
                for field in fields:
                    if field not in cols[table]:
                        missing.append(table + "." + field)
        if missing:
            raise RuntimeError("Missing fields: " + ", ".join(sorted(set(missing))))
        return tables
    finally:
        db.close()

def configure():
    present = preflight()
    p = QgsProject.instance()
    if p.isDirty():
        raise RuntimeError("Save or discard unsaved QGIS edits before running.")
    p.clear()
    p.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    # QGIS project setting: relative paths; avoids QgsProject.FilePathType.
    p.writeEntry("Paths", "/Absolute", False)
    p.setFileName(str(TEMP))
    layers = {}
    for name in SPATIAL + CORE + REFERENCES + OPTIONAL:
        if name not in present:
            continue
        layer = QgsVectorLayer(GPKG.as_posix() + "|layername=" + name, name, "ogr")
        if not layer.isValid():
            raise RuntimeError("OGR could not load: " + name)
        p.addMapLayer(layer, False)
        layers[name] = layer

    tree = p.layerTreeRoot()
    for title, names in (
        ("01 Mapping", SPATIAL),
        ("02 Observations", CORE),
        ("03 Reference tables", REFERENCES),
        ("04 Import and QC", OPTIONAL)
    ):
        group = tree.addGroup(title)
        for name in names:
            if name in layers:
                node = group.addLayer(layers[name])
                node.setItemVisibilityChecked(name in SPATIAL)
        group.setExpanded(title == "01 Mapping")

    for table, fields in LOOKUPS.items():
        layer = layers[table]
        for field, reference in fields.items():
            idx = layer.fields().indexFromName(field)
            ref = layers[reference]
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup(
                "ValueRelation", {
                    "Layer": ref.id(),
                    "Key": "code", "Value": "label_en",
                    "AllowNull": True, "AllowMulti": False,
                    "OrderByValue": True, "UseCompleter": False,
                    "FilterExpression": '"active" = 1'
                }))

    for table, field in (
        ("video_line", "line_uuid"),
        ("survey", "survey_uuid"),
        ("line_attachment", "attachment_uuid")
    ):
        idx = layers[table].fields().indexFromName(field)
        layers[table].setDefaultValueDefinition(idx, QgsDefaultValue("uuid()"))

    # QgsEditFormConfig.setReadOnly(), NOT QgsVectorLayer.setReadOnly().
    v = layers["video_line"]
    form = v.editFormConfig()
    for field in ("source_kobo_id", "source_kobo_uuid",
                  "source_form_version"):
        idx = v.fields().indexFromName(field)
        if idx >= 0:
            form.setReadOnly(idx, True)
    v.setEditFormConfig(form)

    rels = {}
    for parent, pk, child, ck in RELATIONS:
        rel = QgsRelation()
        rel.setId("rel_" + parent + "_" + child)
        rel.setName(child.replace("_", " ").title())
        rel.setReferencedLayer(layers[parent].id())
        rel.setReferencingLayer(layers[child].id())
        rel.addFieldPair(ck, pk)
        if not rel.isValid():
            raise RuntimeError("Invalid QGIS relation: " + parent + " -> " + child)
        p.relationManager().addRelation(rel)
        rels[child] = rel

    def set_tabs(table, tabs):
        layer = layers[table]
        cfg = layer.editFormConfig()
        cfg.setLayout(QgsEditFormConfig.TabLayout)
        cfg.clearTabs()
        for title, fields, children in tabs:
            tab = QgsAttributeEditorContainer(title, None)
            tab.setIsGroupBox(False)
            for field in fields:
                idx = layer.fields().indexFromName(field)
                tab.addChildElement(QgsAttributeEditorField(field, idx, tab))
            # Related layers are registered as project relations above.
            # Do not instantiate QgsAttributeEditorRelation here: its SIP
            # constructor signatures differ between QGIS 3.x releases.
            # Configure embedded relation widgets later in QGIS GUI.
            cfg.addTab(tab)
        layer.setEditFormConfig(cfg)

    set_tabs("video_line", VIDEO_TABS)
    set_tabs("line_classification", CLASS_TABS)
    set_tabs("survey", (
        ("Survey", ("survey_uuid", "cruise_number", "vessel_code",
                    "region_code", "source_version"), ("video_line",)),
    ))
    for name in SPATIAL:
        layers[name].setDisplayExpression('"station_id"')

    # Transactional project file replacement: don't touch the previous
    # .qgz until the complete new .qgz has been successfully written.
    if TEMP.exists():
        TEMP.unlink()
    if not p.write():
        raise RuntimeError("QGIS failed to write staging project: " + str(TEMP))
    if not TEMP.is_file() or TEMP.stat().st_size == 0:
        raise RuntimeError("Staging project is missing/empty")
    if PROJECT.exists():
        backup = ROOT / (
            "mgk_qfield_v1_backup_" +
            datetime.now().strftime("%Y%m%d_%H%M%S") + ".qgz")
        shutil.copy2(PROJECT, backup)
        print("Backup:", backup)
    os.replace(str(TEMP), str(PROJECT))
    p.setFileName(str(PROJECT))
    print("SUCCESS:", PROJECT)
    print("Loaded tables:", len(layers), "Relations:", len(rels))
    print("GeoPackage was NOT modified.")
    print("Reopen the .qgz. Relations are registered; embedded relation widgets are not configured.")
    return PROJECT

if __name__ == "__main__":
    configure()
