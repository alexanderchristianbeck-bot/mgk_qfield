# -*- coding: utf-8 -*-
"""MGK v3 batch 05: native drag-and-drop forms, six Kobo sections."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mgk_common import (field_index, get_layers, read_project, save_project, mark, require,
                         selected_codes)
from qgis.core import (Qgis, QgsAttributeEditorContainer, QgsAttributeEditorField,
                       QgsExpression, QgsOptionalExpression)

# A conditional tuple contains group title, QGIS expression and field names.
# Native containers are used instead of custom Python/Qt forms for QField.
SECTIONS = [
    ("Metadata", [
        "status", "vessel_name", "region_name", "cruise_number", "p_number", "station_id",
        "replicate_number", "toktlogger_event", "rov_name", "transponder_code",
        ("Other transponder", '"transponder_code" = \'transponder_other\'', ["transponder_other"]),
        "laser_distance_cm", "line_start_datetime", "start_depth_m",
        "line_end_datetime", "end_depth_m", "position_source_code", "position_accuracy_code",
        "technical_assessment", "general_comments",
    ]),
    ("Samples", [
        "bio_sample_count", "bio_sample_comments", "sediment_sample_count", "sediment_sample_comments",
        "edna_sample_count", "edna_sample_comments", "site_image", "biigle_frame_count",
    ]),
    ("NiN", [
        "major_type_code",
        ("General major type requirements", '"major_type_code" = \'major_type_none\'',
         ["substrate_stability_code", "light_availability_code"]),
        "exposure_code", "fine_material_code", "substrate_codes",
    ]),
    ("Ecosystem structure and function", [
        "biological_cover_code", "megafauna_density_code", "fish_abundance_code",
        "ecosystem_function_codes",
        ("Other ecosystem function",
         f"array_contains({selected_codes('ecosystem_function_codes')}, 'ecosystem_function_other')",
         ["ecosystem_function_other"]),
        "ecosystem_function_comments", "red_listed_presence_code",
        ("Red-listed species names", '"red_listed_presence_code" = \'red_listed_presence_yes\'',
         ["red_listed_names"]),
        "heterogeneity_code",
    ]),
    ("Ecosystem composition", [
        "dominant_group_code", "dominant_taxon_code",
        ("Other dominant taxon", '"dominant_taxon_code" = \'taxon_other\'', ["dominant_taxon_other"]),
        "dominant_percent", "secondary_group_code", "secondary_taxon_code",
        ("Other secondary taxon", '"secondary_taxon_code" = \'taxon_other\'', ["secondary_taxon_other"]),
    ]),
    ("Human impact", [
        "impact_litter_code", "impact_lost_gear_code", "impact_manmade_objects_code",
        "impact_trawlmarks_code", "impact_eutrophication_code", "impact_invasive_species_code",
    ]),
]

ALIASES = {
    "status": "Registration status",
    "vessel_name": "Vessel name", "region_name": "Region name", "cruise_number": "Cruise number",
    "p_number": "P number (planned station)", "station_id": "Station ID",
    "replicate_number": "Attempt / replicate number", "toktlogger_event": "Toktlogger event ID",
    "rov_name": "ROV / camera platform name", "transponder_code": "Transponder type",
    "transponder_other": "Specify other transponder", "laser_distance_cm": "Laser distance (cm)",
    "line_start_datetime": "Line start date and time", "line_end_datetime": "Line end date and time",
    "start_depth_m": "Start seabed elevation (m, negative below sea level)",
    "end_depth_m": "End seabed elevation (m, negative below sea level)",
    "position_source_code": "Positional data source", "position_accuracy_code": "Positional data accuracy",
    "technical_assessment": "Technical assessment / problems", "general_comments": "General comments",
    "bio_sample_count": "Number of biological samples", "bio_sample_comments": "Biological sample comments",
    "sediment_sample_count": "Number of geological / sediment samples",
    "sediment_sample_comments": "Geological / sediment sample comments",
    "edna_sample_count": "Number of water (eDNA) samples", "edna_sample_comments": "eDNA sample comments",
    "site_image": "Representative image of the site", "biigle_frame_count": "Frames extracted for BIIGLE",
    "major_type_code": "Major type classification requirements",
    "substrate_stability_code": "Substrate stability", "light_availability_code": "Light availability",
    "exposure_code": "Exposure", "fine_material_code": "Fine material (clay, mud) content",
    "substrate_codes": "Type of substrate (select all that apply)",
    "biological_cover_code": "Biological cover – relative to visible substrate",
    "megafauna_density_code": "Mobile megafauna density – time in field of view",
    "fish_abundance_code": "Fish abundance", "ecosystem_function_codes": "Ecosystem functions (select all that apply)",
    "ecosystem_function_other": "Describe other ecosystem function",
    "ecosystem_function_comments": "Comments about ecosystem function",
    "red_listed_presence_code": "Presence of red-listed species", "red_listed_names": "Name(s) of red-listed species",
    "heterogeneity_code": "Heterogeneity",
    "dominant_group_code": "Dominant taxon group", "dominant_taxon_code": "Dominant taxon / subgroup",
    "dominant_taxon_other": "Specify other dominant taxon",
    "dominant_percent": "Dominant taxon proportion of biological cover (%)",
    "secondary_group_code": "Secondary taxon group (optional)",
    "secondary_taxon_code": "Secondary taxon / subgroup (optional)",
    "secondary_taxon_other": "Specify other secondary taxon",
    "impact_litter_code": "Litter", "impact_lost_gear_code": "Lost fishing gear",
    "impact_manmade_objects_code": "Manmade objects (placed there on purpose)",
    "impact_trawlmarks_code": "Trawlmarks", "impact_eutrophication_code": "Eutrophication",
    "impact_invasive_species_code": "Invasive species",
}

def add_field(layer, container, field, found):
    if field in found:
        raise RuntimeError(f"Duplicate form field: {field}")
    idx = field_index(layer, field)
    container.addChildElement(QgsAttributeEditorField(field, idx, container))
    found.add(field)

def main():
    p = read_project()
    require(p, 4)
    line = get_layers(p)["video_transect"]
    for field, alias in ALIASES.items():
        line.setFieldAlias(field_index(line, field), alias)
    config = line.editFormConfig()
    config.setLayout(Qgis.AttributeFormLayout.DragAndDrop)
    config.clearTabs()
    root = config.invisibleRootContainer()
    found = set()
    for title, fields in SECTIONS:
        tab = QgsAttributeEditorContainer(title, root)
        tab.setType(Qgis.AttributeEditorContainerType.Tab)
        tab.setColumnCount(1)
        root.addChildElement(tab)
        for item in fields:
            if isinstance(item, str):
                add_field(line, tab, item, found)
            else:
                name, expression, children = item
                expr = QgsExpression(expression)
                if expr.hasParserError():
                    raise RuntimeError(f"Bad visibility expression: {expr.parserErrorString()}")
                group = QgsAttributeEditorContainer(name, tab)
                group.setType(Qgis.AttributeEditorContainerType.GroupBox)
                group.setColumnCount(1)
                group.setVisibilityExpression(QgsOptionalExpression(expr, True))
                tab.addChildElement(group)
                for child in children:
                    add_field(line, group, child, found)
    expected = {field.name() for field in line.fields()} - {"fid", "transect_uuid"}
    if found != expected or set(ALIASES) != expected:
        raise RuntimeError(f"Form field coverage differs: missing {expected-found}, unexpected {found-expected}")
    for field in found:
        config.setLabelOnTop(field_index(line, field), True)
    line.setEditFormConfig(config)
    mark(p, 5)
    save_project(p)
    print(f"PASS 05: {len(SECTIONS)} sections, {len(found)} visible/conditional fields, 6 conditional groups")

if __name__ == "__main__":
    main()
