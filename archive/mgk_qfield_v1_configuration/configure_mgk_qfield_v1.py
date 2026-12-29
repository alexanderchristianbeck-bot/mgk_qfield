# Marine Grunnkart / QField: configure the existing GeoPackage as a QGIS project.
# QGIS 3.x. Run via runpy.run_path(...) in the QGIS Python Console.
# Does not modify the GeoPackage. Backs up an existing .qgz before replacing it.
from pathlib import Path
import shutil
from datetime import datetime
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsEditorWidgetSetup, QgsRelation,
    QgsAttributeEditorContainer, QgsAttributeEditorField,
    QgsAttributeEditorRelation, QgsDefaultValue,
    QgsCoordinateReferenceSystem, QgsEditFormConfig,
)

ROOT = Path.home().joinpath('Documents', 'data', 'Marine_Grunnkart', 'mgk_qfield', 'marine_grunnkart_qfield')
DB = ROOT / "mgk_qfield_v1.gpkg"
OUTPUT = ROOT / "mgk_qfield_v1.qgz"
if not DB.is_file():
    raise FileNotFoundError("Missing GeoPackage: " + str(DB))

p = QgsProject.instance()
# Refuse to silently discard unsaved changes in the current project.
if p.isDirty():
    raise RuntimeError("Current QGIS project has unsaved changes. Save it, then rerun.")
if OUTPUT.exists():
    backup = OUTPUT.with_name("mgk_qfield_v1_backup_" +
                              datetime.now().strftime("%Y%m%d_%H%M%S") + ".qgz")
    shutil.copy2(OUTPUT, backup)
    print("Existing project backed up:", backup)
p.clear()
p.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
p.setFileName(str(OUTPUT))
p.writeEntry("Paths", "/Absolute", False)

spatial = ["station_point", "video_line"]
main = ["survey", "line_classification", "line_sample", "line_substrate",
        "line_ecosystem_function", "line_impact", "line_attachment"]
refs = ["ref_vessel", "ref_region", "ref_rov", "ref_transponder",
        "ref_position_source", "ref_position_accuracy", "ref_nin_major_type",
        "ref_exposure", "ref_fine_material", "ref_substrate",
        "ref_biological_cover", "ref_megafauna_density", "ref_fish_abundance",
        "ref_ecosystem_function", "ref_heterogeneity", "ref_taxon",
        "ref_impact_type", "ref_impact_severity"]
optional = ["ref_alias", "migration_issue", "kobo_raw"]
layers = {}
for name in spatial + main + refs + optional:
    v = QgsVectorLayer(DB.as_posix() + "|layername=" + name, name, "ogr")
    if not v.isValid():
        if name in optional:
            print("Optional table not loaded:", name)
            continue
        raise RuntimeError("Unable to load GeoPackage table: " + name)
    p.addMapLayer(v, False)
    layers[name] = v

# Group the layer tree so field operators see only mapping layers.
tree = p.layerTreeRoot()
groups = {
    "01 Field mapping": spatial,
    "02 Observations and child tables": main,
    "03 Reference catalogues": refs,
    "04 Import and quality control": optional
}
for title, names in groups.items():
    group = tree.addGroup(title)
    for name in names:
        if name in layers:
            node = group.addLayer(layers[name])
            node.setItemVisibilityChecked(name in spatial)
    if title != "01 Field mapping":
        group.setExpanded(False)

def field_index(v, field):
    idx = v.fields().indexFromName(field)
    if idx < 0:
        print("WARNING: missing field", v.name(), field)
    return idx

def value_relation(table, field, ref):
    v, r = layers[table], layers[ref]
    idx = field_index(v, field)
    if idx >= 0:
        v.setEditorWidgetSetup(idx, QgsEditorWidgetSetup("ValueRelation", {
            "Layer": r.id(), "Key": "code", "Value": "label_en",
            "AllowNull": True, "AllowMulti": False,
            "OrderByValue": True, "UseCompleter": False,
            "FilterExpression": '"active" = 1'
        }))

mapping = {
    "survey": {"vessel_code": "ref_vessel", "region_code": "ref_region"},
    "video_line": {"rov_code": "ref_rov", "transponder_code": "ref_transponder",
                   "position_source_code": "ref_position_source",
                   "position_accuracy_code": "ref_position_accuracy"},
    "line_classification": {
        "major_type_1": "ref_nin_major_type", "major_type_2": "ref_nin_major_type",
        "major_type_3": "ref_nin_major_type", "exposure_code": "ref_exposure",
        "fine_material_code": "ref_fine_material",
        "biological_cover_code": "ref_biological_cover",
        "megafauna_density_code": "ref_megafauna_density",
        "fish_abundance_code": "ref_fish_abundance",
        "heterogeneity_code": "ref_heterogeneity",
        "dominant_taxon_code": "ref_taxon",
        "secondary_taxon_code": "ref_taxon"},
    "line_substrate": {"code": "ref_substrate"},
    "line_ecosystem_function": {"code": "ref_ecosystem_function"},
    "line_impact": {"impact_code": "ref_impact_type",
                    "severity_code": "ref_impact_severity"}
}
for table, cols in mapping.items():
    for field, ref in cols.items():
        value_relation(table, field, ref)

def default(table, field, expression):
    v = layers[table]
    idx = field_index(v, field)
    if idx >= 0:
        v.setDefaultValueDefinition(idx, QgsDefaultValue(expression))

default("video_line", "line_uuid", "uuid()")
default("survey", "survey_uuid", "uuid()")
default("line_attachment", "attachment_uuid", "uuid()")
default("video_line", "record_status", "'draft'")

# Historical source fields are preserved but not editable in the form.
for field in ("source_kobo_id", "source_kobo_uuid", "source_form_version"):
    idx = field_index(layers["video_line"], field)
    if idx >= 0:
        layers["video_line"].setReadOnly(idx, True)

# QGIS relations; not SQLite FK enforcement.
relations = {}
specs = [
    ("video_line", "survey_uuid", "survey", "survey_uuid"),
    ("line_classification", "line_uuid", "video_line", "line_uuid"),
    ("line_sample", "line_uuid", "video_line", "line_uuid"),
    ("line_substrate", "line_uuid", "video_line", "line_uuid"),
    ("line_ecosystem_function", "line_uuid", "video_line", "line_uuid"),
    ("line_impact", "line_uuid", "video_line", "line_uuid"),
    ("line_attachment", "line_uuid", "video_line", "line_uuid")
]
for child, ck, parent, pk in specs:
    rel = QgsRelation()
    rel.setId("rel_" + parent + "_" + child)
    rel.setName(child.replace("_", " ").title())
    rel.setReferencingLayer(layers[child].id())
    rel.setReferencedLayer(layers[parent].id())
    rel.addFieldPair(ck, pk)
    if not rel.isValid():
        raise RuntimeError("Invalid relation: " + parent + " -> " + child)
    p.relationManager().addRelation(rel)
    relations[child] = rel

def build_tabs(layer_name, tabs):
    v = layers[layer_name]
    config = v.editFormConfig()
    config.setLayout(QgsEditFormConfig.TabLayout)
    config.clearTabs()
    for title, fields, child_tables in tabs:
        tab = QgsAttributeEditorContainer(title, None)
        tab.setIsGroupBox(False)
        tab.setColumnCount(1)
        for field in fields:
            idx = field_index(v, field)
            if idx >= 0:
                tab.addChildElement(QgsAttributeEditorField(field, idx, tab))
        for child in child_tables:
            rel = relations[child]
            editor = QgsAttributeEditorRelation(rel.name(), tab)
            editor.setRelation(rel)
            tab.addChildElement(editor)
        config.addTab(tab)
    v.setEditFormConfig(config)

build_tabs("video_line", [
    ("01 Station", ["station_id", "survey_uuid", "p_number", "attempt_number",
                    "toktlogger_event", "rov_code", "transponder_code",
                    "laser_distance_cm"], []),
    ("02 Position", ["start_datetime", "end_datetime", "start_lat", "start_lon",
                     "end_lat", "end_lon", "start_depth_m", "end_depth_m",
                     "start_accuracy_m", "end_accuracy_m",
                     "position_source_code", "position_accuracy_code"], []),
    ("03 NiN classification", ["classification_version"], ["line_classification"]),
    ("04 Samples", [], ["line_sample"]),
    ("05 Ecosystem", [], ["line_substrate", "line_ecosystem_function"]),
    ("06 Human impact", [], ["line_impact"]),
    ("07 Media and comments", ["technical_assessment", "general_comments",
                               "record_status"], ["line_attachment"])
])
build_tabs("survey", [
    ("Survey metadata", ["cruise_number", "vessel_code", "region_code",
                         "source_version"], ["video_line"])
])
build_tabs("line_classification", [
    ("NiN", ["major_type_1", "major_type_2", "major_type_3",
             "exposure_code", "fine_material_code"], []),
    ("Structure", ["biological_cover_code", "megafauna_density_code",
                   "fish_abundance_code", "red_listed_species",
                   "heterogeneity_code"], []),
    ("Composition", ["dominant_taxon_code", "dominant_taxon_percent",
                     "secondary_taxon_code", "other_taxon_text",
                     "other_secondary_taxon_text", "ecosystem_comments"], [])
])

# Basic field widgets for media and comments.
for table, fields in {
    "video_line": ["general_comments", "technical_assessment"],
    "line_classification": ["ecosystem_comments"],
    "line_sample": ["biological_comments", "geological_comments", "edna_comments"]
}.items():
    for field in fields:
        idx = field_index(layers[table], field)
        if idx >= 0:
            layers[table].setEditorWidgetSetup(idx, QgsEditorWidgetSetup("TextEdit", {
                "IsMultiline": True
            }))
idx = field_index(layers["line_attachment"], "relative_path")
if idx >= 0:
    layers["line_attachment"].setEditorWidgetSetup(idx, QgsEditorWidgetSetup(
        "ExternalResource", {"RelativeStorage": 1, "DocumentViewer": 1,
                             "StorageMode": 0}
    ))

# Imported incomplete lines remain valid records; they are not a map-based
# new-feature capture workflow. QField GPS capture will be added separately.
for name in spatial:
    layers[name].setDisplayExpression('"station_id"')

if not p.write():
    raise RuntimeError("Unable to save project: " + str(OUTPUT))
print("SUCCESS:", OUTPUT)
print("Layers:", len(layers), "QGIS relations:", len(relations))
print("NOTE: no GeoPackage data was changed.")
print("NEXT: reopen project; inspect Value Relation widgets and child forms.")
