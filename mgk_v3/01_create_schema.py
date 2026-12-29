# -*- coding: utf-8 -*-
"""MGK v3 - batch 01: create an empty, portable GeoPackage.
Run with runpy.run_path(..., run_name="__main__") in QGIS.
Place this script in the intended mgk_v3 project directory.
No project is loaded or modified. Existing GeoPackages are never overwritten.
"""
from pathlib import Path
import sqlite3
import uuid

from osgeo import gdal, ogr, osr

gdal.UseExceptions()

OUTPUT = Path(__file__).resolve().parent / "mgk_v3.gpkg"

# Each entry: field name, OGR type. Text has no arbitrary length limit.
T = ogr.OFTString
I = ogr.OFTInteger
R = ogr.OFTReal
DT = ogr.OFTDateTime

# A single record per video line / attempt. Form groups are not separate tables.
GROUPS = {
    "Metadata": [
        ("vessel_name", T), ("region_name", T), ("cruise_number", T),
        ("p_number", T), ("station_id", T), ("replicate_number", I),
        ("toktlogger_event", T), ("rov_name", T),
        ("transponder_code", T), ("transponder_other", T), ("laser_distance_cm", I),
        ("line_start_datetime", DT), ("start_depth_m", R),
        ("line_end_datetime", DT), ("end_depth_m", R),
        ("position_source_code", T), ("position_accuracy_code", T),
        ("technical_assessment", T), ("general_comments", T),
    ],
    "Samples": [
        ("bio_sample_count", I), ("bio_sample_comments", T),
        ("sediment_sample_count", I), ("sediment_sample_comments", T),
        ("edna_sample_count", I), ("edna_sample_comments", T),
        ("site_image", T), ("biigle_frame_count", I),
    ],
    "NiN": [
        ("major_type_code", T), ("substrate_stability_code", T),
        ("light_availability_code", T), ("exposure_code", T),
        ("fine_material_code", T), ("substrate_codes", T),
    ],
    "Ecosystem structure and function": [
        ("biological_cover_code", T), ("megafauna_density_code", T),
        ("fish_abundance_code", T), ("ecosystem_function_codes", T),
        ("ecosystem_function_other", T), ("ecosystem_function_comments", T),
        ("red_listed_presence_code", T), ("red_listed_names", T),
        ("heterogeneity_code", T),
    ],
    "Ecosystem composition": [
        ("dominant_group_code", T), ("dominant_taxon_code", T),
        ("dominant_taxon_other", T), ("dominant_percent", I),
        ("secondary_group_code", T), ("secondary_taxon_code", T),
        ("secondary_taxon_other", T),
    ],
    "Human impact": [
        ("impact_litter_code", T), ("impact_lost_gear_code", T),
        ("impact_manmade_objects_code", T), ("impact_trawlmarks_code", T),
        ("impact_eutrophication_code", T), ("impact_invasive_species_code", T),
    ],
}

# UUID is required and unique. Batch 04 will set the QGIS uuid() default.
# External imports must populate this field explicitly.

def add_field(layer, name, field_type, *, required=False, unique=False, default=None):
    field = ogr.FieldDefn(name, field_type)
    field.SetNullable(not required)
    if unique:
        field.SetUnique(True)
    if default is not None:
        field.SetDefault(default)
    result = layer.CreateField(field)
    if result != ogr.OGRERR_NONE:
        raise RuntimeError(f"Could not create {layer.GetName()}.{name}: {result}")

def create_database(path):
    driver = ogr.GetDriverByName("GPKG")
    if driver is None:
        raise RuntimeError("GDAL GeoPackage driver unavailable")
    ds = driver.CreateDataSource(str(path))
    if ds is None:
        raise RuntimeError("Cannot create GeoPackage")
    try:
        crs = osr.SpatialReference()
        if crs.ImportFromEPSG(4326) != 0:
            raise RuntimeError("Cannot load EPSG:4326")
        line = ds.CreateLayer(
            "video_transect", crs, ogr.wkbLineString,
            options=["FID=fid", "GEOMETRY_NAME=geom", "SPATIAL_INDEX=YES"],
        )
        if line is None:
            raise RuntimeError("Cannot create video_transect")
        add_field(line, "transect_uuid", T, required=True, unique=True)
        add_field(line, "status", T, required=True, default="'draft'")
        for fields in GROUPS.values():
            for name, field_type in fields:
                add_field(line, name, field_type)

        # Each choice has a globally unique key, e.g. transponder_hipap.
        # Domain lets the form filter one physical lookup table per question.
        choices = ds.CreateLayer("ref_choice", geom_type=ogr.wkbNone,
                                 options=["FID=fid", "ASPATIAL_VARIANT=GPKG_ATTRIBUTES"])
        if choices is None:
            raise RuntimeError("Cannot create ref_choice")
        for name, field_type in [("choice_code", T), ("domain", T),
                                 ("label", T), ("sort_order", I)]:
            add_field(choices, name, field_type, required=True,
                      unique=(name == "choice_code"))

        # group_code refers to a choice_code in ref_choice domain taxon_group.
        # Both composition selectors share these records.
        taxa = ds.CreateLayer("ref_taxon", geom_type=ogr.wkbNone,
                              options=["FID=fid", "ASPATIAL_VARIANT=GPKG_ATTRIBUTES"])
        if taxa is None:
            raise RuntimeError("Cannot create ref_taxon")
        for name, field_type in [("taxon_code", T), ("group_code", T),
                                 ("label", T), ("scientific_name", T),
                                 ("sort_order", I)]:
            add_field(taxa, name, field_type, required=(name != "scientific_name"),
                      unique=(name == "taxon_code"))
        ds.FlushCache()
    finally:
        # Release layer handles before closing the dataset (especially Windows).
        line = choices = taxa = None
        ds = None

    # SQLite index for the future filtered dropdowns, no custom triggers yet.
    with sqlite3.connect(str(path)) as con:
        con.execute("CREATE INDEX ix_ref_choice_domain ON ref_choice(domain, sort_order)")
        con.execute("CREATE INDEX ix_ref_taxon_group ON ref_taxon(group_code, sort_order)")

def validate(path):
    expected = {
        "video_transect": {"fid", "geom", "transect_uuid", "status"}
            | {name for fields in GROUPS.values() for name, _ in fields},
        "ref_choice": {"fid", "choice_code", "domain", "label", "sort_order"},
        "ref_taxon": {"fid", "taxon_code", "group_code", "label", "scientific_name", "sort_order"},
    }
    with sqlite3.connect(str(path)) as con:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity failure"
        registered = dict(con.execute("SELECT table_name, data_type FROM gpkg_contents"))
        assert registered == {"video_transect": "features", "ref_choice": "attributes",
                              "ref_taxon": "attributes"}, registered
        geom = con.execute(
            "SELECT geometry_type_name, srs_id, z, m FROM gpkg_geometry_columns "
            "WHERE table_name='video_transect'"
        ).fetchone()
        assert geom == ("LINESTRING", 4326, 0, 0), geom
        for table, fields in expected.items():
            info = con.execute(f'PRAGMA table_info("{table}")').fetchall()
            assert {r[1] for r in info} == fields, f"Field mismatch: {table}"
            assert [(r[1], r[2].upper()) for r in info if r[5]] == [("fid", "INTEGER")], table
            assert con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] == 0
            print(f"  OK {table}: {len(fields)} columns (including fid / geometry where applicable)")
        assert not con.execute("PRAGMA foreign_key_check").fetchall()
    # Use OGR to test real draft insertion, including explicit UUIDs and the draft status default. Roll back.
    ds = ogr.Open(str(path), 1)
    if ds is None:
        raise RuntimeError("OGR could not reopen the database")
    layer = ds.GetLayerByName("video_transect")
    started = False
    try:
        if ds.StartTransaction() != ogr.OGRERR_NONE:
            raise RuntimeError("Cannot begin test transaction")
        started = True
        for _ in range(2):
            feature = ogr.Feature(layer.GetLayerDefn())
            feature.SetField("transect_uuid", str(uuid.uuid4()))
            feature.SetGeometry(ogr.CreateGeometryFromWkt("LINESTRING (5 60, 5.001 60.001)"))
            if layer.CreateFeature(feature) != ogr.OGRERR_NONE:
                raise RuntimeError("Draft insertion test failed")
            feature = None
        layer.ResetReading()
        records = [(f.GetField("transect_uuid"), f.GetField("status")) for f in layer]
        assert len(records) == 2 and len({r[0] for r in records}) == 2, records
        assert all(uuid.UUID(r[0]).version == 4 and r[1] == "draft" for r in records), records
    finally:
        if started:
            result = ds.RollbackTransaction()
            if result != ogr.OGRERR_NONE:
                raise RuntimeError("Cannot roll back test records")
        layer = None
        ds = None
    with sqlite3.connect(str(path)) as con:
        assert con.execute("SELECT count(*) FROM video_transect").fetchone()[0] == 0
    print("  OK draft insertion, unique UUIDs, default status and rollback")

def main():
    print("MGK v3 | batch 01 | create schema")
    print(f"Target: {OUTPUT}")
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing database: {OUTPUT}")
    tmp = OUTPUT.with_name(f".mgk_v3_{uuid.uuid4().hex}.gpkg")
    try:
        print("STEP 1: Create three tables")
        create_database(tmp)
        print("STEP 2: Validate database")
        validate(tmp)
        if OUTPUT.exists():
            raise FileExistsError(f"Target appeared during build: {OUTPUT}")
        # Publish the completed file only after validation, without replacing
        # any existing target. Both paths are in the same folder.
        import os
        os.link(tmp, OUTPUT)
        print(f"PASS 01: 3 tables created and tested: {OUTPUT}")
    finally:
        for suffix in ("", "-wal", "-shm", "-journal"):
            candidate = Path(str(tmp) + suffix)
            if candidate.exists():
                candidate.unlink()

if __name__ == "__main__":
    main()
