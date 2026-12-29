"""MGK v2 schema builder. Run from QGIS Python console using runpy.run_path.
Standard Python CLI builds database only: python build_mgk_v2.py --db-only
Outputs beside script in mgk_v2/; refuses overwrite. No historical migration.
Reference labels are provisional, not an official classification catalogue.
"""
from pathlib import Path
import sqlite3
import sys

REFS = {'ref_biological_cover': [('intermediate', 'About equal', 'screenshot', 0),
                          ('little', 'Less than half', 'screenshot', 0),
                          ('much', 'More than half', 'screenshot', 0)],
 'ref_ecosystem_function': [('bioturbation', 'Bioturbation', 'screenshot', 0),
                            ('egg_aggregations', 'Egg aggregations', 'screenshot', 0),
                            ('feeding_hunting_ground', 'Feeding/hunting ground', 'screenshot', 0),
                            ('juvenile_aggregations', 'Juvenile aggregations', 'screenshot', 0),
                            ('migration_corridor', 'Migration/corridor', 'screenshot', 0),
                            ('other', 'Other', 'screenshot', 0),
                            ('presence_of_very_old_very_larg',
                             'Presence of multiple very old/large organisms',
                             'screenshot',
                             0),
                            ('sherter_refuge', 'Shelter/refuge', 'screenshot', 0)],
 'ref_exposure': [('intermediate_don_t_know', 'Intermediate/don’t know', 'screenshot', 0),
                  ('very_exposed', 'Very exposed', 'screenshot', 0),
                  ('very_sheltered', 'Very sheltered', 'screenshot', 0)],
 'ref_fine_material': [('little', 'Very little fine material', 'proposed canonical code; verify XLSForm', 0),
                       ('intermediate_unknown',
                        'Intermediate / do not know',
                        'proposed canonical code; verify XLSForm',
                        0),
                       ('abundant',
                        'Very abundant fine material',
                        'proposed canonical code; verify XLSForm',
                        0)],
 'ref_fish_abundance': [('high', 'Often many fish in field of view', 'screenshot', 0),
                        ('intermediate', 'Occasional fish encounters', 'screenshot', 0),
                        ('low', 'No fish encounters (or only anecdotal)', 'screenshot', 0)],
 'ref_heterogeneity': [('continuous_even', 'Continuous/even', 'screenshot', 0),
                       ('gradient_gradually_changing', 'Gradient/gradually changing', 'screenshot', 0),
                       ('patchy', 'Patchy', 'screenshot', 0),
                       ('single__crisp_boundary', 'Single, crisp boundary', 'screenshot', 0)],
 'ref_impact_severity': [('high', 'High', 'screenshot', 0),
                         ('intermediate', 'Intermediate/don’t know', 'screenshot', 0),
                         ('low', 'Low', 'screenshot', 0),
                         ('absent', 'Absent', 'proposed; scientific review', 0),
                         ('unknown', 'Unknown', 'proposed; scientific review', 0),
                         ('not_assessed', 'Not assessed', 'proposed; scientific review', 0)],
 'ref_impact_type': [('eutrophication', 'Eutrophication', 'screenshot', 0),
                     ('invasive_species', 'Invasive species', 'screenshot', 0),
                     ('litter', 'Litter', 'screenshot', 0),
                     ('lost_gear', 'Lost fishing gear', 'screenshot', 0),
                     ('manmade_objects', 'Manmade objects', 'screenshot', 0),
                     ('trawlmarks', 'Trawlmarks', 'screenshot', 0)],
 'ref_light_regime': [('aphotic', 'Aphotic', 'screenshot', 0), ('euphotic', 'Euphotic', 'screenshot', 0)],
 'ref_megafauna_density': [('option_1', 'Less than half (provisional)', 'screenshot', 0),
                           ('option_2', 'About equal (provisional)', 'screenshot', 0),
                           ('option_3', 'More than half (provisional)', 'screenshot', 0)],
 'ref_ngu_dk': [('DK_0', 'Blandet sediment', 'supplied NGU polygons; observed subset', 0),
                ('DK_AB', 'Slam (leir/silt)', 'supplied NGU polygons; observed subset', 0),
                ('DK_C', 'Sand', 'supplied NGU polygons; observed subset', 0),
                ('DK_EFGH', 'Stein/blokk/fjell', 'supplied NGU polygons; observed subset', 0)],
 'ref_ngu_fi': [('FI_a', 'Finmaterialfattige sedimenter', 'supplied NGU polygons; observed subset', 0),
                ('FI_b', 'Litt finmaterialrike sedimenter', 'supplied NGU polygons; observed subset', 0),
                ('FI_c', 'Temmelig finmaterialrike sedimenter', 'supplied NGU polygons; observed subset', 0),
                ('FI_d', 'Finmaterialrike sedimenter', 'supplied NGU polygons; observed subset', 0)],
 'ref_nin_major_type': [('none_of_the_above', 'None of the above', 'screenshot', 0),
                        ('significantly__and_intentional', 'Significantly human modified', 'screenshot', 0)],
 'ref_position_accuracy': [('acceptable', 'Acceptable', 'screenshot', 0),
                           ('good', 'Good', 'screenshot', 0),
                           ('poor', 'Poor', 'screenshot', 0)],
 'ref_position_source': [('camera_carrying_platform_transponder',
                          'Camera-carrying platform transponder',
                          'screenshot',
                          0),
                         ('phone_gps', 'Phone GPS on board the vessel', 'screenshot', 0),
                         ('small_boat', 'Small boat', 'screenshot', 0),
                         ('vessel_gps', 'Vessel GPS', 'screenshot', 0)],
 'ref_red_list_status': [('yes', 'Yes', 'proposed; verify XLSForm', 0),
                         ('no', 'No', 'proposed; verify XLSForm', 0),
                         ('unknown', 'Unknown', 'proposed; verify XLSForm', 0)],
 'ref_region': [('Kvænangen', 'Kvænangen', 'kobo_export', 0),
                ('Loppa', 'Loppa', 'kobo_export', 0),
                ('Varanberfjorden', 'Varanberfjorden', 'kobo_export', 0),
                ('Varanger', 'Varanger', 'kobo_export', 0),
                ('Varangerfjord', 'Varangerfjord', 'kobo_export', 0),
                ('Varangerfjorden', 'Varangerfjorden', 'kobo_export', 0),
                ('Varangerfjrden', 'Varangerfjrden', 'kobo_export', 0)],
 'ref_rov': [('Freyja', 'Freyja', 'kobo_export', 0),
             ('NGU ROV Argus Mini', 'Ngu rov argus mini', 'kobo_export', 0)],
 'ref_substrate': [('bacterial_mats', 'Bacterial mats', 'screenshot', 0),
                   ('coarse_organic_material', 'Coarse organic material', 'screenshot', 0),
                   ('consolidated_clay', 'Consolidated clay', 'screenshot', 0),
                   ('coral_rubble', 'Coral rubble', 'screenshot', 0),
                   ('coralline_algae', 'Coralline algae', 'screenshot', 0),
                   ('coralline_algal_pavement', 'Coralline algal pavement', 'screenshot', 0),
                   ('drift_material', 'Drift material', 'screenshot', 0),
                   ('mud_with_organic_rich_mud_gyttja', 'Mud with organic-rich mud/gyttja', 'screenshot', 0),
                   ('peat_substrate', 'Peat substrate', 'screenshot', 0),
                   ('shell_sand_bioclastic_sand', 'Shell sand/bioclastic sand', 'screenshot', 0),
                   ('sponge_spicule_mats', 'Sponge spicule mats', 'screenshot', 0),
                   ('steep_rock_faces', 'Hard bottom/steep rock faces', 'screenshot', 0)],
 'ref_substrate_stability': [('hard__stable_substrate', 'Hard/stable substrate', 'screenshot', 0),
                             ('soft__mobile_sediment', 'Soft/mobile sediment', 'screenshot', 0)],
 'ref_taxon': [('ac___anemones_or_cerianthids', 'Ac   anemones or cerianthids', 'kobo_export', 0),
               ('ascidian_mats__including_colon', 'Ascidian mats  including colon', 'kobo_export', 0),
               ('b1___bivalves___mussels___horse_mussel__',
                'B1   bivalves   mussels   horse mussel',
                'kobo_export',
                0),
               ('bh___bryozoan_or_hydrozoan__erect_branch',
                'Bh   bryozoan or hydrozoan  erect branch',
                'kobo_export',
                0),
               ('bivalves__', 'Bivalves', 'kobo_export', 0),
               ('bivalves___scallop___variegate', 'Bivalves   scallop   variegate', 'kobo_export', 0),
               ('ca1___coralline_algae___encrusting_coral',
                'Ca1   coralline algae   encrusting coral',
                'kobo_export',
                0),
               ('ca2___coralline_algae___maerl', 'Ca2   coralline algae   maerl', 'kobo_export', 0),
               ('cc___cup_corals', 'Cc   cup corals', 'kobo_export', 0),
               ('e___echinoderms___sea_cucumbers', 'E   echinoderms   sea cucumbers', 'kobo_export', 0),
               ('g___gorgonian_corals', 'G   gorgonian corals', 'kobo_export', 0),
               ('other', 'Other', 'kobo_export', 0),
               ('s1___sponges___demosponges__class_demosp',
                'S1   sponges   demosponges  class demosp',
                'kobo_export',
                0),
               ('s2___sponges___encrusting_sponges__exten',
                'S2   sponges   encrusting sponges  exten',
                'kobo_export',
                0),
               ('s3___sponges___glass_sponges__class_hexa',
                'S3   sponges   glass sponges  class hexa',
                'kobo_export',
                0),
               ('sc___soft_corals__neptheids___family_nep',
                'Sc   soft corals  neptheids   family nep',
                'kobo_export',
                0),
               ('sp___sea_pens', 'Sp   sea pens', 'kobo_export', 0),
               ('there_is_no_clear_dominant_group', 'There is no clear dominant group', 'kobo_export', 0),
               ('tunicate_mats__including_colon', 'Tunicate mats  including colon', 'kobo_export', 0),
               ('w1___worms___tube_building__reef_forming',
                'W1   worms   tube building  reef forming',
                'kobo_export',
                0),
               ('w2___worms___soft_tube_polychaetes',
                'W2   worms   soft tube polychaetes',
                'kobo_export',
                0)],
 'ref_transponder': [('_pap', 'µPAP', 'screenshot', 0),
                     ('hipap', 'HiPAP', 'screenshot', 0),
                     ('other', 'Other', 'screenshot', 0)],
 'ref_vessel': [('FF Geologen', 'Ff geologen', 'kobo_export', 0),
                ('Geologen', 'Geologen', 'kobo_export', 0),
                ('PIA', 'Pia', 'kobo_export', 0)]}
PROFILES = [(1,
  'DK_EFGH',
  'FI_b',
  6,
  6,
  5,
  3,
  80,
  'Veldig lite slam (2-10%)',
  'Veldig lite sand (<10%)',
  'Veldig lite grus (2-10%)',
  'Få eller ingen stein/blokk (<10%)',
  'Fjell med tynt eller usammenhengende sedimentdekke'),
 (40,
  'DK_AB',
  'FI_d',
  70,
  29,
  1,
  0,
  0,
  'Veldig slamholdig (60-90%)',
  'Litt sandholdig (10-30%)',
  'Ubetydelig grusinnhold (<2%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (80,
  'DK_C',
  'FI_c',
  29,
  70,
  1,
  0,
  0,
  'Litt slamholdig (10-30%)',
  'Veldig sandholdig (60-90%)',
  'Ubetydelig grusinnhold (<2%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (100,
  'DK_C',
  'FI_a',
  4,
  95,
  1,
  0,
  0,
  'Veldig lite slam (2-10%)',
  'Ren sand (>90%)',
  'Ubetydelig grusinnhold (<2%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (115,
  'DK_AB',
  'FI_d',
  60,
  25,
  15,
  0,
  0,
  'Veldig slamholdig (60-90%)',
  'Litt sandholdig (10-30%)',
  'Litt grusholdig (10-30%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (120,
  'DK_C',
  'FI_b',
  25,
  60,
  15,
  0,
  0,
  'Litt slamholdig (10-30%)',
  'Veldig sandholdig (60-90%)',
  'Litt grusholdig (10-30%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (130,
  'DK_C',
  'FI_a',
  4,
  80,
  16,
  0,
  0,
  'Veldig lite slam (2-10%)',
  'Veldig sandholdig (60-90%)',
  'Litt grusholdig (10-30%)',
  'Få eller ingen stein/blokk (<10%)',
  'Bartfjell/harde sedimenter fraværende'),
 (185,
  'DK_0',
  'FI_a',
  1,
  33,
  33,
  33,
  0,
  'Ubetydelig slaminnhold (<2%)',
  'Ganske sandholdig (30-60%)',
  'Ganske grusholdig (30-90%)',
  'Mange stein/blokk (30-60%)',
  'Bartfjell/harde sedimenter fraværende'),
 (204,
  'DK_0',
  'FI_c',
  30,
  30,
  20,
  20,
  0,
  'Ganske slamholdig (30-60%)',
  'Ganske sandholdig (30-60%)',
  'Litt grusholdig (10-30%)',
  'Noen stein/blokk (10-30%)',
  'Bartfjell/harde sedimenter fraværende'),
 (205,
  'DK_0',
  'FI_c',
  30,
  30,
  5,
  35,
  0,
  'Ganske slamholdig (30-60%)',
  'Ganske sandholdig (30-60%)',
  'Veldig lite grus (2-10%)',
  'Mange stein/blokk (30-60%)',
  'Bartfjell/harde sedimenter fraværende'),
 (206,
  'DK_0',
  'FI_c',
  30,
  30,
  15,
  25,
  0,
  'Ganske slamholdig (30-60%)',
  'Ganske sandholdig (30-60%)',
  'Litt grusholdig (10-30%)',
  'Noen stein/blokk (10-30%)',
  'Bartfjell/harde sedimenter fraværende'),
 (215,
  'DK_0',
  'FI_a',
  1,
  30,
  29,
  40,
  0,
  'Ubetydelig slaminnhold (<2%)',
  'Ganske sandholdig (30-60%)',
  'Litt grusholdig (10-30%)',
  'Mange stein/blokk (30-60%)',
  'Bartfjell/harde sedimenter fraværende')]
CORE_DDL = ['CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL,srs_id INTEGER NOT NULL PRIMARY KEY,organization TEXT NOT NULL,organization_coordsys_id INTEGER NOT NULL,definition TEXT NOT NULL,description TEXT)', "CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY,data_type TEXT NOT NULL,identifier TEXT UNIQUE,description TEXT DEFAULT '',last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),min_x DOUBLE,min_y DOUBLE,max_x DOUBLE,max_y DOUBLE,srs_id INTEGER,CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id))", 'CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL,column_name TEXT NOT NULL,geometry_type_name TEXT NOT NULL,srs_id INTEGER NOT NULL,z TINYINT NOT NULL,m TINYINT NOT NULL,PRIMARY KEY (table_name,column_name),FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id),FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name))']
SRS = [('Undefined Cartesian', -1, 'NONE', -1, 'undefined', 'undefined'), ('Undefined Geographic', 0, 'NONE', 0, 'undefined', 'undefined'), ('WGS 84 geodetic', 4326, 'EPSG', 4326, 'GEOGCS["WGS 84",DATUM["World Geodetic System 1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]', 'WGS84')]

# Field specifications: SQL type/constraints; reference fields are added below.
TABLES = {
    'survey': 'survey_uuid TEXT NOT NULL UNIQUE, cruise_number TEXT, comments TEXT',
    'video_transect': '''transect_uuid TEXT NOT NULL UNIQUE, survey_uuid TEXT NOT NULL REFERENCES survey(survey_uuid),
        station_id TEXT, p_number TEXT, attempt_number TEXT, toktlogger_event TEXT,
        other_transponder TEXT, laser_distance_cm REAL CHECK(laser_distance_cm >= 0),
        start_datetime DATETIME, end_datetime DATETIME, start_accuracy_m REAL, end_accuracy_m REAL,
        technical_assessment TEXT, general_comments TEXT, classification_version TEXT,
        source_kobo_id TEXT, source_kobo_uuid TEXT UNIQUE, source_form_version TEXT,
        record_status TEXT DEFAULT 'draft', geom LINESTRING,
        red_listed_species_name TEXT, ecosystem_comments TEXT, other_ecosystem_function TEXT,
        dominant_taxon_percent REAL CHECK(dominant_taxon_percent BETWEEN 0 AND 100),
        other_taxon_text TEXT, other_secondary_taxon_text TEXT,
        biological_count INTEGER CHECK(biological_count >= 0), geological_count INTEGER CHECK(geological_count >= 0),
        edna_count INTEGER CHECK(edna_count >= 0), biological_comments TEXT, geological_comments TEXT,
        edna_comments TEXT, biigle_frames INTEGER CHECK(biigle_frames >= 0)''',
    'station_point': '''point_uuid TEXT NOT NULL UNIQUE, transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid),
        position_role TEXT, depth_m REAL, accuracy_m REAL, observed_at DATETIME, geom POINT''',
    'line_substrate': 'transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid)',
    'line_ecosystem_function': 'transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid)',
    'line_impact': 'transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid)',
    'line_attachment': '''transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid),
        relative_path TEXT, source_url TEXT, media_type TEXT''',
    'line_ngu_interpretation': '''transect_uuid TEXT NOT NULL REFERENCES video_transect(transect_uuid),
        sediment_code INTEGER REFERENCES ref_ngu_sediment(code), method TEXT, interpreted_by TEXT,
        interpreted_at DATETIME, source_version TEXT, comments TEXT''',
}
LOOKUPS = {
    'survey': {'vessel_code':'ref_vessel','region_code':'ref_region'},
    'video_transect': {'rov_code':'ref_rov','transponder_code':'ref_transponder',
        'position_source_code':'ref_position_source','position_accuracy_code':'ref_position_accuracy',
        'major_type_code':'ref_nin_major_type','substrate_stability_code':'ref_substrate_stability',
        'light_regime_code':'ref_light_regime','exposure_code':'ref_exposure','fine_material_code':'ref_fine_material',
        'biological_cover_code':'ref_biological_cover','megafauna_density_code':'ref_megafauna_density',
        'fish_abundance_code':'ref_fish_abundance','red_list_status_code':'ref_red_list_status',
        'heterogeneity_code':'ref_heterogeneity','dominant_taxon_code':'ref_taxon','secondary_taxon_code':'ref_taxon'},
    'line_substrate': {'code':'ref_substrate'},
    'line_ecosystem_function': {'code':'ref_ecosystem_function'},
    'line_impact': {'impact_code':'ref_impact_type','severity_code':'ref_impact_severity'},
}
UNIQUE = {'line_substrate':'transect_uuid,code','line_ecosystem_function':'transect_uuid,code','line_impact':'transect_uuid,impact_code'}
RELATIONS = [('survey','survey_uuid','video_transect','survey_uuid')] + [
    ('video_transect','transect_uuid',t,'transect_uuid') for t in TABLES if t not in ('survey','video_transect')]
GEOMS = {'video_transect':'LINESTRING','station_point':'POINT'}

def build_database(path):
    if path.exists():
        raise FileExistsError(path)
    db = sqlite3.connect(path)
    try:
        db.execute('PRAGMA application_id=1196444487')
        db.execute('PRAGMA user_version=10300')
        db.execute('PRAGMA foreign_keys=ON')
        for ddl in CORE_DDL: db.execute(ddl)
        db.executemany('INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)', SRS)
        def register(name):
            spatial = name in GEOMS
            db.execute('INSERT INTO gpkg_contents(table_name,data_type,identifier,srs_id) VALUES (?,?,?,?)',
                       (name,'features' if spatial else 'attributes',name,4326 if spatial else None))
            if spatial: db.execute('INSERT INTO gpkg_geometry_columns VALUES (?,?,?,?,?,?)',(name,'geom',GEOMS[name],4326,0,0))
        for name, rows in REFS.items():
            db.execute(f'CREATE TABLE {name}(fid INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, label TEXT NOT NULL, source TEXT, verified INTEGER NOT NULL DEFAULT 0)')
            db.executemany(f'INSERT INTO {name}(code,label,source,verified) VALUES (?,?,?,?)',rows)
            register(name)
        db.execute('''CREATE TABLE ref_ngu_sediment(fid INTEGER PRIMARY KEY AUTOINCREMENT, code INTEGER NOT NULL UNIQUE,
            dk_code TEXT NOT NULL REFERENCES ref_ngu_dk(code), fi_code TEXT NOT NULL REFERENCES ref_ngu_fi(code),
            mud_pct INTEGER, sand_pct INTEGER, gravel_pct INTEGER, stone_block_pct INTEGER, rock_pct INTEGER,
            mud_class TEXT, sand_class TEXT, gravel_class TEXT, stone_block_class TEXT, rock_class TEXT,
            CHECK(mud_pct+sand_pct+gravel_pct+stone_block_pct+rock_pct=100))''')
        db.executemany('INSERT INTO ref_ngu_sediment(code,dk_code,fi_code,mud_pct,sand_pct,gravel_pct,stone_block_pct,rock_pct,mud_class,sand_class,gravel_class,stone_block_class,rock_class) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',PROFILES)
        register('ref_ngu_sediment')
        for name, fields in TABLES.items():
            extra = [f'{f} TEXT REFERENCES {r}(code)' for f,r in LOOKUPS.get(name,{}).items()]
            if name in UNIQUE: extra.append(f'UNIQUE({UNIQUE[name]})')
            db.execute(f'CREATE TABLE {name}(fid INTEGER PRIMARY KEY AUTOINCREMENT, '+', '.join([fields]+extra)+')')
            register(name)
        for parent,pk,child,fk in RELATIONS:
            db.execute(f'CREATE INDEX idx_{child}_{fk} ON {child}({fk})')
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        db.commit()
    except Exception:
        db.close(); path.unlink(missing_ok=True); raise
    finally: db.close()
    print('PASS: database created',path)

def build_project(dbpath, projectpath):
    from qgis.core import (QgsProject,QgsVectorLayer,QgsCoordinateReferenceSystem,QgsRelation,
                           QgsEditorWidgetSetup,QgsDefaultValue,Qgis,QgsRelationContext)
    p=QgsProject()  # independent of currently open desktop project
    p.setFileName(str(projectpath))
    p.setFilePathStorage(Qgis.FilePathType.Relative)
    p.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
    layers={}
    for title,names in [('Registration',list(TABLES)),('Reference tables',list(REFS)+['ref_ngu_sediment'])]:
        group=p.layerTreeRoot().addGroup(title)
        for name in names:
            layer=QgsVectorLayer(dbpath.as_posix()+'|layername='+name,name,'ogr')
            if not layer.isValid(): raise RuntimeError('Invalid layer: '+name)
            p.addMapLayer(layer,False); node=group.addLayer(layer); layers[name]=layer
            node.setItemVisibilityChecked(name in GEOMS)
            if name.startswith('ref_'): layer.setReadOnly(True)
        group.setExpanded(title=='Registration')
    def widget(table,field,ref,label='label'):
        layer=layers[table]; idx=layer.fields().indexFromName(field)
        if idx<0: raise RuntimeError(table+'.'+field)
        layer.setEditorWidgetSetup(idx,QgsEditorWidgetSetup('ValueRelation',{'Layer':layers[ref].id(),'Key':'code','Value':label,'AllowNull':True,'OrderByValue':True,'AllowMulti':False}))
    for table,fields in LOOKUPS.items():
        for field,ref in fields.items(): widget(table,field,ref)
    widget('line_ngu_interpretation','sediment_code','ref_ngu_sediment','code')
    for table,field in [('survey','survey_uuid'),('video_transect','transect_uuid'),('station_point','point_uuid')]:
        layer=layers[table]; layer.setDefaultValueDefinition(layer.fields().indexFromName(field),QgsDefaultValue('uuid()'))
    layers['survey'].setDisplayExpression('"cruise_number"')
    layers['video_transect'].setDisplayExpression('"station_id"')
    for parent,pk,child,fk in RELATIONS:
        r=QgsRelation(QgsRelationContext(p)); r.setId('rel_'+child); r.setName(parent+' → '+child)
        r.setReferencedLayer(layers[parent].id()); r.setReferencingLayer(layers[child].id()); r.addFieldPair(fk,pk)
        if not r.isValid(): raise RuntimeError(f'Invalid relation: {child}; parent={parent}, fields={fk}/{pk}, reason={r.validationError() if hasattr(r, "validationError") else "unknown"}')
        p.relationManager().addRelation(r)
        print(f"PASS: relation {parent} -> {child}", flush=True)
    layers['video_transect'].setEditorWidgetSetup(layers['video_transect'].fields().indexFromName('survey_uuid'),QgsEditorWidgetSetup('RelationReference',{'Relation':'rel_video_transect','AllowNULL':False}))
    if not p.write(): raise RuntimeError('Could not save project')
    print('PASS: QGIS project saved; relations:',len(RELATIONS))

def main():
    root=Path(__file__).resolve().parent/'mgk_v2'; root.mkdir(exist_ok=True)
    db=root/'mgk_v2.gpkg'; project=root/'mgk_v2.qgz'
    if project.exists(): raise FileExistsError('Project exists; refusing to overwrite: '+str(project))
    if db.exists():
        import sqlite3
        with sqlite3.connect(db.as_uri()+'?mode=ro', uri=True) as conn:
            assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not conn.execute('PRAGMA foreign_key_check').fetchall()
            actual={r[0] for r in conn.execute('SELECT table_name FROM gpkg_contents')}
            expected=set(TABLES)|set(REFS)|{'ref_ngu_sediment'}
            if not expected <= actual: raise RuntimeError('Missing tables: '+str(expected-actual))
        print('PASS: reusing existing database', db, flush=True)
    else:
        build_database(db)
    if '--db-only' not in sys.argv: build_project(db,project)

if __name__=='__main__': main()
