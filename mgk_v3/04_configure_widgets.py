# -*- coding: utf-8 -*-
"""MGK v3 batch 04: native QGIS/QField attribute widgets, no Python form code."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mgk_common import (ROOT, CHOICE_FIELDS, TAXON_FIELDS, REUSE_FIELDS,
                         field_index, get_layers, read_project, save_project, mark, require)
from qgis.core import QgsEditorWidgetSetup, QgsDefaultValue, QgsExpression
from qgis.gui import QgsFileWidget, QgsExternalResourceWidget

def set_widget(layer, field, widget, cfg):
    layer.setEditorWidgetSetup(field_index(layer, field), QgsEditorWidgetSetup(widget, cfg))

def relation_cfg(reference, key, filter_expression, *, multiple=False):
    if QgsExpression(filter_expression).hasParserError():
        raise RuntimeError(f"Invalid filter: {filter_expression}")
    return {
        "Layer": reference.id(), "LayerName": reference.name(),
        "LayerSource": reference.source(), "LayerProviderName": reference.providerType(),
        "Key": key, "Value": "label", "FilterExpression": filter_expression,
        "AllowNull": True, "AllowMulti": multiple, "UseCompleter": False,
        "OrderByValue": False, "NofColumns": 1,
        # Supported in newer QGIS; older versions may ignore ordering settings.
        "OrderByField": True, "OrderField": "sort_order",
    }

def main():
    p = read_project()
    require(p, 3)
    layers = get_layers(p)
    line, choices, taxa = (layers[n] for n in ("video_transect", "ref_choice", "ref_taxon"))
    for field, (domain, multiple) in CHOICE_FIELDS.items():
        set_widget(line, field, "ValueRelation", relation_cfg(
            choices, "choice_code", f"\"domain\" = '{domain}'", multiple=multiple))
    for field in TAXON_FIELDS:
        rank = field.split("_", 1)[0]
        expression = f"\"group_code\" = current_value('{rank}_group_code')"
        if rank == "secondary":
            expression += (' AND "taxon_code" <> \'taxon_no_clear_dominant\''
                           ' AND ("taxon_code" = \'taxon_other\' OR '
                           '"taxon_code" <> coalesce(current_value(\'dominant_taxon_code\'), \'\'))')
        set_widget(line, field, "ValueRelation", relation_cfg(taxa, "taxon_code", expression))
    set_widget(line, "status", "ValueMap", {"map": [
        {"Draft": "draft"}, {"Finalized": "finalized"}]})
    set_widget(line, "fid", "Hidden", {})
    set_widget(line, "transect_uuid", "Hidden", {})
    for field in ("line_start_datetime", "line_end_datetime"):
        set_widget(line, field, "DateTime", {
            "allow_null": True, "calendar_popup": True,
            "display_format": "yyyy-MM-dd HH:mm:ss", "field_format": "yyyy-MM-dd HH:mm:ss",
            "field_iso_format": True})
    for field in ("technical_assessment", "general_comments", "bio_sample_comments",
                  "sediment_sample_comments", "edna_sample_comments", "ecosystem_function_comments",
                  "red_listed_names"):
        set_widget(line, field, "TextEdit", {"IsMultiline": True, "UseHtml": False})
    set_widget(line, "dominant_percent", "Range", {
        "Min": 0, "Max": 100, "Step": 1, "AllowNull": True, "Style": "SpinBox"})
    # Store a relative path, not image bytes. QField can select/capture a photo
    # with its native attachment widget. The project folder travels together.
    (ROOT / "DCIM").mkdir(exist_ok=True)
    set_widget(line, "site_image", "ExternalResource", {
        "FileWidget": True, "FileWidgetButton": True,
        "RelativeStorage": int(QgsFileWidget.RelativeProject),
        "StorageMode": int(QgsFileWidget.GetFile),
        "DocumentViewer": int(QgsExternalResourceWidget.Image),
        "FileWidgetFilter": "Images (*.jpg *.jpeg *.png *.webp)",
    })
    # Generate UUID when a new feature is made; never regenerate on editing.
    # Only status and UUID have defaults. All scientific dropdowns begin blank.
    for field, expression in (("transect_uuid", "uuid('WithoutBraces')"), ("status", "'draft'")):
        line.setDefaultValueDefinition(field_index(line, field), QgsDefaultValue(expression, False))
    cfg = line.editFormConfig()
    for idx, field in enumerate(line.fields()):
        cfg.setReuseLastValue(idx, field.name() in REUSE_FIELDS)
    for field in ("fid", "transect_uuid"):
        cfg.setReadOnly(field_index(line, field), True)
    line.setEditFormConfig(cfg)
    mark(p, 4)
    save_project(p)
    print(f"PASS 04: {len(CHOICE_FIELDS) + len(TAXON_FIELDS)} reference widgets; 2 taxon cascades; UUID/status defaults")

if __name__ == "__main__":
    main()
