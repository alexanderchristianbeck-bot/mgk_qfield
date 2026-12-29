# -*- coding: utf-8 -*-
"""MGK v3 batch 06: hard QGIS form constraints, permitting incomplete drafts.

Constraints are native QGIS expressions. They do not install database triggers;
external imports must validate separately. Reference membership is compiled from
the GeoPackage at build time; rerun batch 06 after changing the catalog.
"""
from pathlib import Path
import sys
from collections import defaultdict
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mgk_common import (CHOICE_FIELDS, field_index, get_layers, read_project, save_project,
                         selected_codes, mark, require)
from qgis.core import QgsExpression, QgsFieldConstraints

def lit(value):
    return QgsExpression.quotedString(value)

def col(field):
    return QgsExpression.quotedColumnRef(field)

def is_blank(field):
    return f"trim(coalesce(to_string({col(field)}), '')) = ''"

def present(field):
    return f"NOT ({is_blank(field)})"

def permitted(field, legal_values):
    if not legal_values:
        raise RuntimeError("Empty legal reference set: " + field)
    return f"({is_blank(field)} OR {col(field)} IN ({', '.join(lit(v) for v in legal_values)}))"

def in_final(expr):
    return f"(coalesce(\"status\",'draft') <> 'finalized' OR ({expr}))"

def make_rules(layers):
    # Store a list per field so range, reference and completeness checks can
    # coexist in one expression constraint.
    rules = defaultdict(list)
    domains = defaultdict(list)
    taxon_by_group = defaultdict(list)
    for f in layers["ref_choice"].getFeatures():
        domains[f["domain"]].append(f["choice_code"])
    for f in layers["ref_taxon"].getFeatures():
        taxon_by_group[f["group_code"]].append(f["taxon_code"])

    def add(field, expr, message):
        # coalesce handles SQL/QGIS three-valued logic (unknown is not valid).
        rules[field].append((f"coalesce(({expr}), false)", message))

    for field, (domain, multiple) in CHOICE_FIELDS.items():
        legal = sorted(domains[domain])
        if not legal:
            raise RuntimeError(f"Missing {domain} references")
        if not multiple:
            add(field, permitted(field, legal), "Select a value from the reference list")
        else:
            values = selected_codes(field)
            legal_array = "array(" + ", ".join(lit(v) for v in legal) + ")"
            pattern = '^[{]([a-z0-9_]+(,[a-z0-9_]+)*|"[a-z0-9_]+"(,"[a-z0-9_]+")*)[}]$'
            expression = (
                f"({is_blank(field)} OR {col(field)} = '{{}}' OR ("
                f"regexp_match({col(field)}, {lit(pattern)}) > 0 "
                f"AND array_length(array_filter({values}, NOT array_contains({legal_array}, @element))) = 0 "
                f"AND array_length(array_distinct({values})) = array_length({values})))"
            )
            # QGIS represents text multiselect values as {"code1","code2"}
            # (the unquoted form is also accepted). No
            # commas, spaces, quote characters in any of our canonical codes.
            add(field, expression, "Select only distinct values from the reference list")

    for rank in ("dominant", "secondary"):
        field = rank + "_taxon_code"
        group = rank + "_group_code"
        cases = []
        for code, values in sorted(taxon_by_group.items()):
            if rank == "secondary":
                values = [v for v in values if v != "taxon_no_clear_dominant"]
            if values:
                cases.append(f"({col(group)} = {lit(code)} AND {col(field)} IN ({', '.join(lit(v) for v in sorted(values))}))")
        add(field, f"({is_blank(field)} OR ({' OR '.join(cases)}))",
            "Taxon must belong to the selected group")
        # The selected group and taxon are intentionally redundant for form
        # filtering. This rule stops stale child values after changing parent.
        if rank == "secondary":
            add(field, f"({is_blank(field)} OR {col(field)} = 'taxon_other' OR "
                f"{col(field)} <> coalesce(\"dominant_taxon_code\", ''))",
                "Secondary taxon must differ from dominant taxon")
            add(field, in_final(f"({is_blank(group)} OR {present(field)})"),
                "Select a secondary taxon or clear its group when finalizing")
    for field in ("replicate_number", "laser_distance_cm", "bio_sample_count",
                  "sediment_sample_count", "edna_sample_count", "biigle_frame_count"):
        add(field, f"{col(field)} IS NULL OR {col(field)} >= 0", "Value must be non-negative")
    for field in ("start_depth_m", "end_depth_m"):
        add(field, f"{col(field)} IS NULL OR {col(field)} <= 0", "Seabed elevation must be zero or negative")
    add("dominant_percent", '"dominant_percent" IS NULL OR "dominant_percent" BETWEEN 0 AND 100',
        "Proportion must be 0–100 percent")
    add("line_end_datetime", '"line_end_datetime" IS NULL OR "line_start_datetime" IS NULL '
        'OR "line_end_datetime" >= "line_start_datetime"', "End date/time precedes start")

    # Mandatory Kobo fields (asterisks in supplied screenshots).
    required = (
        "vessel_name", "region_name", "cruise_number", "station_id", "line_start_datetime",
        "major_type_code", "biological_cover_code", "megafauna_density_code", "fish_abundance_code",
        "dominant_group_code", "dominant_taxon_code",
    )
    for field in required:
        add(field, in_final(present(field)), "Required to finalize the registration")

    # Conditional completeness. This is the proposed business logic, not
    # reconstructed hidden Kobo relevance/constraint expressions.
    for field in ("substrate_stability_code", "light_availability_code"):
        add(field, in_final(f'"major_type_code" <> \'major_type_none\' OR {present(field)}'),
            "Required for None of the above")
    for selector, code, detail in (
        ("transponder_code", "transponder_other", "transponder_other"),
        ("red_listed_presence_code", "red_listed_presence_yes", "red_listed_names"),
        ("dominant_taxon_code", "taxon_other", "dominant_taxon_other"),
        ("secondary_taxon_code", "taxon_other", "secondary_taxon_other"),
    ):
        add(detail, in_final(f'coalesce({col(selector)}, \'\') <> {lit(code)} OR {present(detail)}'),
            "Provide the requested details before finalizing")
    add("ecosystem_function_other", in_final(
        f"NOT array_contains({selected_codes('ecosystem_function_codes')}, 'ecosystem_function_other') "
        f"OR {present('ecosystem_function_other')}"), "Specify the other ecosystem function")

    # Status is the single finalization switch. Repeat all field checks here
    # to catch edits even when a conditional field is hidden or on another tab.
    all_checks = [expr for items in rules.values() for expr, _ in items]
    geometry_check = 'coalesce(NOT is_empty($geometry) AND is_valid($geometry) AND num_points($geometry) >= 2, false)'
    add("status", '"status" IN (\'draft\', \'finalized\')', "Choose Draft or Finalized")
    add("status", in_final(" AND ".join([geometry_check, *all_checks])),
        "Incomplete or invalid registration: review required fields, dates, geometry and selections")
    return rules

def main():
    p = read_project()
    require(p, 5)
    layers = get_layers(p)
    line = layers["video_transect"]
    rules = make_rules(layers)
    for field, checks in rules.items():
        expression = " AND ".join(f"({expr})" for expr, _ in checks)
        parsed = QgsExpression(expression)
        if parsed.hasParserError():
            raise RuntimeError(f"Constraint {field}: {parsed.parserErrorString()}")
        idx = field_index(line, field)
        line.setConstraintExpression(idx, expression, "; ".join(message for _, message in checks))
        line.setFieldConstraint(idx, QgsFieldConstraints.ConstraintExpression, QgsFieldConstraints.ConstraintStrengthHard)
    mark(p, 6)
    save_project(p)
    print(f"PASS 06: {len(rules)} fields with expression constraints; draft/finalization checks")

if __name__ == "__main__":
    main()
