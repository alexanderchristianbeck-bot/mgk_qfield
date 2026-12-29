# -*- coding: utf-8 -*-
"""MGK v3 batch 07: non-destructive checks on the saved project and database.

Creates synthetic in-memory features only; no data rows are inserted. Checks
native QGIS expression behavior, not the QField device runtime.
"""
from pathlib import Path
import sqlite3
import sys
import uuid
import zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mgk_common import (DATABASE, PROJECT, CHOICE_FIELDS, TAXON_FIELDS, REUSE_FIELDS,
                         field_index, get_layers, read_project, require)
from qgis.core import (Qgis, QgsAttributeEditorContainer, QgsAttributeEditorField,
                       QgsExpression, QgsExpressionContext, QgsExpressionContextUtils,
                       QgsFeature, QgsGeometry, QgsFieldConstraints, QgsVectorLayerUtils)
from qgis.PyQt.QtCore import QDateTime

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def field_failures(layer, feature):
    failures = {}
    for idx, field in enumerate(layer.fields()):
        ok, errors = QgsVectorLayerUtils.validateAttribute(
            layer, feature, idx, QgsFieldConstraints.ConstraintStrengthHard)
        if not ok:
            failures[field.name()] = errors
    return failures

def expect_valid(layer, feature, description):
    failures = field_failures(layer, feature)
    check(not failures, f"{description}: {failures}")
    print(f"  OK {description}")

def expect_invalid(layer, feature, field, description):
    failures = field_failures(layer, feature)
    check(field in failures, f"{description}: expected failure for {field}, got {failures}")
    print(f"  OK rejects {description}")

def apply(feature, values):
    result = QgsFeature(feature)
    for field, value in values.items():
        result[field] = value
    return result

def filter_keys(project, layer, field, form_feature):
    # Evaluate the same stored ValueRelation filter in the form scope.
    # Does not depend on the GUI singleton or open a widget.
    config = layer.editorWidgetSetup(field_index(layer, field)).config()
    ref = project.mapLayer(config["Layer"])
    check(ref is not None and ref.isValid(), f"Invalid reference for {field}")
    expr = QgsExpression(config["FilterExpression"])
    context = QgsExpressionContext()
    context.appendScope(QgsExpressionContextUtils.formScope(form_feature, "SingleEditMode"))
    context.setFields(ref.fields())
    check(expr.prepare(context), f"Cannot prepare {field}: {expr.evalErrorString()}")
    result = set()
    for f in ref.getFeatures():
        context.setFeature(f)
        value = expr.evaluate(context)
        check(not expr.hasEvalError(), f"Filter {field}: {expr.evalErrorString()}")
        if value == True:  # QGIS may return 1 rather than a Python bool
            result.add(f[config["Key"]])
    return result

def main():
    p = read_project()
    for batch in (3, 4, 5, 6):
        require(p, batch)
    layers = get_layers(p)
    line = layers["video_transect"]
    check(layers["ref_choice"].readOnly() and layers["ref_taxon"].readOnly(),
          "Reference tables must be read-only")
    check(p.filePathStorage() == Qgis.FilePathType.Relative, "Project path storage is not relative")
    with zipfile.ZipFile(PROJECT) as z:
        xml = ET.fromstring(z.read(next(x for x in z.namelist() if x.endswith(".qgs"))))
        for node in xml.findall("./projectlayers/maplayer"):
            name = node.findtext("layername")
            check(node.findtext("datasource") == f"./{DATABASE.name}|layername={name}",
                  f"Wrong relative path for {name}")
    conn = sqlite3.connect(str(DATABASE))
    try:
        check(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "GeoPackage is corrupt")
        check(not conn.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key check failed")
        before = conn.execute("SELECT count(*) FROM video_transect").fetchone()[0]
    finally:
        conn.close()

    for field in (*CHOICE_FIELDS, *TAXON_FIELDS):
        setup = line.editorWidgetSetup(field_index(line, field))
        check(setup.type() == "ValueRelation", f"Missing reference widget: {field}")
        config = setup.config()
        check(config["AllowNull"], f"Drafts require blank selections: {field}")
        check(config["AllowMulti"] == CHOICE_FIELDS.get(field, (None, False))[1],
              f"Wrong selection mode: {field}")
    cfg = line.editFormConfig()
    check(cfg.layout() == Qgis.AttributeFormLayout.DragAndDrop, "Native form layout missing")
    check(len(cfg.tabs()) == 6, "Expected six form sections")
    found, conditions = [], {}
    def walk(element):
        if isinstance(element, QgsAttributeEditorField):
            found.append(element.name())
        elif isinstance(element, QgsAttributeEditorContainer):
            visible = element.visibilityExpression()
            if visible.enabled():
                conditions[element.name()] = visible.data().expression()
            for child in element.children():
                walk(child)
    for tab in cfg.tabs():
        walk(tab)
    expected = {f.name() for f in line.fields()} - {"fid", "transect_uuid"}
    check(len(found) == len(set(found)) and set(found) == expected, "Form field coverage incorrect")
    check(len(conditions) == 6, "Conditional groups missing")
    for i, field in enumerate(line.fields()):
        check(cfg.reuseLastValue(i) == (field.name() in REUSE_FIELDS),
              f"Unexpected reuse setting for {field.name()}")
    print("  OK three layers, relative data paths, read-only lookups, six sections and 56 form fields")

    geometry = QgsGeometry.fromWkt("LINESTRING (5 60, 5.001 60.001)")
    draft = QgsVectorLayerUtils.createFeature(line, geometry)
    second = QgsVectorLayerUtils.createFeature(line, geometry)
    check(draft["status"] == "draft", "Status default missing")
    check(uuid.UUID(draft["transect_uuid"]).version == 4 and
          draft["transect_uuid"] != second["transect_uuid"], "UUID generation failed")
    expect_valid(line, draft, "empty draft and automatic UUID")
    expect_invalid(line, apply(draft, {"status": "finalized"}), "status", "incomplete finalization")

    complete = apply(draft, {
        "status": "finalized", "vessel_name": "TEST", "region_name": "TEST",
        "cruise_number": "TEST", "station_id": "TEST",
        "line_start_datetime": QDateTime.currentDateTimeUtc(),
        "major_type_code": "major_type_none",
        "substrate_stability_code": "substrate_stability_hard_stable",
        "light_availability_code": "light_availability_euphotic",
        "biological_cover_code": "biological_cover_about_equal",
        "megafauna_density_code": "megafauna_density_less_than_half",
        "fish_abundance_code": "fish_abundance_low",
        "dominant_group_code": "taxon_group_macroalgae",
        "dominant_taxon_code": "taxon_sugar_kelp",
        "substrate_codes": '{"substrate_shell_sand","substrate_coral_rubble"}',
        "ecosystem_function_codes": '{"ecosystem_function_egg_aggregations"}',
    })
    expect_valid(line, complete, "complete finalization with native quoted multiselect")
    expect_valid(line, apply(complete, {"substrate_codes": "{substrate_shell_sand,substrate_coral_rubble}"}),
                 "unquoted multiselect import")
    for values, field, label in [
        ({"dominant_percent": 101}, "dominant_percent", "out-of-range percent"),
        ({"start_depth_m": 20}, "start_depth_m", "positive seabed elevation"),
        ({"bio_sample_count": -1}, "bio_sample_count", "negative sample count"),
        ({"line_end_datetime": complete["line_start_datetime"].addSecs(-60)}, "line_end_datetime", "end before start"),
        ({"dominant_group_code": "taxon_group_sponges"}, "dominant_taxon_code", "stale cascading value"),
        ({"transponder_code": "transponder_other"}, "status", "unexplained other transponder"),
        ({"ecosystem_function_codes": '{"ecosystem_function_other"}'}, "status", "unexplained other ecosystem function"),
        ({"red_listed_presence_code": "red_listed_presence_yes"}, "status", "red-listed species without details"),
        ({"substrate_codes": '{"substrate_shell_sand","invalid"}'}, "substrate_codes", "invalid multiple choice"),
        ({"substrate_codes": '{"substrate_shell_sand","substrate_shell_sand"}'}, "substrate_codes", "duplicate multiple choice"),
        ({"secondary_group_code": "taxon_group_macroalgae", "secondary_taxon_code": "taxon_sugar_kelp"},
          "secondary_taxon_code", "same dominant and secondary taxon"),
        ({"secondary_group_code": "taxon_group_macroalgae"}, "status", "secondary group with no taxon"),
    ]:
        expect_invalid(line, apply(complete, values), field, label)
    # Test the two native cascade filters rather than calling a GUI-only
    # formatter on an inactive project.
    check(not filter_keys(p, line, "dominant_taxon_code", draft), "Unselected parent shows child choices")
    check(filter_keys(p, line, "dominant_taxon_code", complete) ==
          {"taxon_oarweed", "taxon_sugar_kelp", "taxon_tangle_kelp"}, "Macroalgae cascade failed")
    sponges = apply(complete, {"dominant_group_code": "taxon_group_sponges"})
    check(filter_keys(p, line, "dominant_taxon_code", sponges) ==
          {"taxon_demosponges", "taxon_encrusting_sponges", "taxon_glass_sponges"}, "Sponges cascade failed")
    secondary = apply(complete, {"secondary_group_code": "taxon_group_macroalgae"})
    check(filter_keys(p, line, "secondary_taxon_code", secondary) ==
          {"taxon_oarweed", "taxon_tangle_kelp"}, "Secondary exclusion cascade failed")
    check(filter_keys(p, line, "transponder_code", draft) ==
          {"transponder_upap", "transponder_hipap", "transponder_other"}, "Domain filtering failed")
    context = QgsExpressionContext()
    context.setFeature(apply(complete, {"ecosystem_function_codes": '{"ecosystem_function_other"}'}))
    context.setFields(line.fields())
    expr = QgsExpression(conditions["Other ecosystem function"])
    check(bool(expr.evaluate(context)) and not expr.hasEvalError(), "Quoted multiselect visibility failed")
    print("  OK both taxon cascades, reference-domain filter and conditional field visibility")
    conn = sqlite3.connect(str(DATABASE))
    try:
        check(conn.execute("SELECT count(*) FROM video_transect").fetchone()[0] == before,
              "Unexpected change in operational records")
    finally:
        conn.close()
    print("PASS 07: project and native QGIS logic validated; no data changes")
    print("Next: open mgk_v3.qgz, test digitizing and package with QFieldSync.")

if __name__ == "__main__":
    main()
