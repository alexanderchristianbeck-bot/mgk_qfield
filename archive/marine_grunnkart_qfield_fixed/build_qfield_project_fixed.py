"""Marine Grunnkart: build QGIS/QField project. QGIS 3.34+.
Run from QGIS Python Console:
    exec(compile(open(r'C:/FULL/PATH/build_qfield_project_fixed.py', encoding='utf-8').read(),
                 r'C:/FULL/PATH/build_qfield_project_fixed.py', 'exec'),
         {'__file__': r'C:/FULL/PATH/build_qfield_project_fixed.py'})
Or use runpy.run_path(path, run_name='__main__').
"""
from pathlib import Path
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsEditorWidgetSetup, QgsRelation,
    QgsAttributeEditorContainer, QgsAttributeEditorField,
    QgsAttributeEditorRelation, QgsDefaultValue, QgsCoordinateReferenceSystem,
    QgsEditFormConfig
)

# Explicit location: works both with runpy and exec() in the QGIS console.
# Edit this only if the GeoPackage is stored in another directory.
ROOT = Path.home().joinpath('Documents', 'data', 'Marine_Grunnkart', 'mgk_qfield', 'marine_grunnkart_qfield_starter', 'marine_grunnkart_qfield')
if not (ROOT / 'marine_grunnkart.gpkg').exists():
    # Supports running from the script's own folder when moved.
    if '__file__' in globals():
        ROOT = Path(__file__).resolve().parent
DB = ROOT / 'marine_grunnkart.gpkg'
if not DB.is_file():
    raise FileNotFoundError(f'GeoPackage not found: {DB}')

p = QgsProject.instance()
p.clear()  # WARNING: closes the currently open project (save it first).
p.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
p.setFileName(str(ROOT / 'marine_grunnkart.qgz'))
# Compatible with QGIS 3.x: store relative paths without depending on enum changes.
p.writeEntry('Paths', '/Absolute', False)

primary = ['station_point', 'video_line', 'survey', 'line_classification',
           'line_sample', 'line_substrate', 'line_ecosystem_function',
           'line_impact', 'line_attachment']
references = ['ref_vessel','ref_region','ref_rov','ref_transponder',
              'ref_position_source','ref_position_accuracy','ref_nin_major_type',
              'ref_exposure','ref_fine_material','ref_substrate',
              'ref_biological_cover','ref_megafauna_density','ref_fish_abundance',
              'ref_ecosystem_function','ref_heterogeneity','ref_taxon',
              'ref_impact_type','ref_impact_severity']
optional = ['ref_alias','migration_issue']
layer = {}
for name in primary + references + optional:
    v = QgsVectorLayer(f'{DB.as_posix()}|layername={name}', name, 'ogr')
    if not v.isValid():
        if name in optional:
            print('Skipping optional table:', name)
            continue
        raise RuntimeError(f'Unable to load table {name} from {DB}')
    p.addMapLayer(v)
    layer[name] = v

for name, v in layer.items():
    node = p.layerTreeRoot().findLayer(v.id())
    if node:
        node.setItemVisibilityChecked(name in ('station_point','video_line'))

# QGIS dropdowns: retain original stored codes, display English labels.
def lookup(table, field, reference):
    if table not in layer or reference not in layer:
        return
    v = layer[table]
    idx = v.fields().indexFromName(field)
    if idx < 0:
        print('Missing field for lookup:', table, field)
        return
    v.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueRelation', {
        'Layer': layer[reference].id(), 'Key': 'code', 'Value': 'label_en',
        'AllowNull': True, 'AllowMulti': False, 'OrderByValue': True,
        'FilterExpression': '"active" = 1', 'UseCompleter': False
    }))

mapping = {
    'video_line': {'rov_code':'ref_rov','transponder_code':'ref_transponder',
                   'position_source_code':'ref_position_source',
                   'position_accuracy_code':'ref_position_accuracy'},
    'survey': {'vessel_code':'ref_vessel','region_code':'ref_region'},
    'line_classification': {
        'major_type_1':'ref_nin_major_type','major_type_2':'ref_nin_major_type',
        'major_type_3':'ref_nin_major_type','exposure_code':'ref_exposure',
        'fine_material_code':'ref_fine_material',
        'biological_cover_code':'ref_biological_cover',
        'megafauna_density_code':'ref_megafauna_density',
        'fish_abundance_code':'ref_fish_abundance',
        'heterogeneity_code':'ref_heterogeneity',
        'dominant_taxon_code':'ref_taxon','secondary_taxon_code':'ref_taxon'},
    'line_substrate': {'code':'ref_substrate'},
    'line_ecosystem_function': {'code':'ref_ecosystem_function'},
    'line_impact': {'impact_code':'ref_impact_type',
                    'severity_code':'ref_impact_severity'}
}
for tablename, fields in mapping.items():
    for fieldname, refname in fields.items():
        lookup(tablename, fieldname, refname)

# UUID based relationships. No relationship depends on station_id uniqueness.
relations = {}
relation_specs = [
    ('line_classification','line_uuid','video_line','line_uuid'),
    ('line_sample','line_uuid','video_line','line_uuid'),
    ('line_substrate','line_uuid','video_line','line_uuid'),
    ('line_ecosystem_function','line_uuid','video_line','line_uuid'),
    ('line_impact','line_uuid','video_line','line_uuid'),
    ('line_attachment','line_uuid','video_line','line_uuid'),
    ('video_line','survey_uuid','survey','survey_uuid')
]
for child, child_key, parent, parent_key in relation_specs:
    rel = QgsRelation()
    rel.setId(f'rel_{parent}_{child}')
    rel.setName(child.replace('_', ' ').title())
    rel.setReferencedLayer(layer[parent].id())
    rel.setReferencingLayer(layer[child].id())
    rel.addFieldPair(child_key, parent_key)
    if not rel.isValid():
        raise RuntimeError(f'Invalid relation {parent} -> {child}: check key fields')
    p.relationManager().addRelation(rel)
    relations[child] = rel

for tablename, fieldname in [('video_line','line_uuid'),('survey','survey_uuid'),
                             ('line_attachment','attachment_uuid')]:
    v = layer[tablename]
    idx = v.fields().indexFromName(fieldname)
    if idx >= 0:
        v.setDefaultValueDefinition(idx, QgsDefaultValue('uuid()', False))

# One form on video_line; related child forms appear as embedded editors.
v = layer['video_line']
config = v.editFormConfig()
config.setLayout(QgsEditFormConfig.TabLayout)
config.clearTabs()

def add_tab(title, fields, children=()):
    tab = QgsAttributeEditorContainer(title, None)
    tab.setIsGroupBox(False)
    tab.setColumnCount(1)
    for fieldname in fields:
        idx = v.fields().indexFromName(fieldname)
        if idx >= 0:
            tab.addChildElement(QgsAttributeEditorField(fieldname, idx, tab))
    for child in children:
        rel = relations[child]
        # QGIS 3.x: relation editor constructor takes a name, not QgsRelation.
        editor = QgsAttributeEditorRelation(rel.name(), tab)
        editor.setRelation(rel)
        tab.addChildElement(editor)
    config.addTab(tab)

add_tab('01 Station', ['station_id','survey_uuid','p_number','attempt_number',
                       'toktlogger_event','rov_code','transponder_code','laser_distance_cm'])
add_tab('02 Position', ['start_datetime','end_datetime','start_lat','start_lon',
                        'end_lat','end_lon','start_depth_m','end_depth_m',
                        'start_accuracy_m','end_accuracy_m',
                        'position_source_code','position_accuracy_code'])
add_tab('03 NiN classification', [], ['line_classification'])
add_tab('04 Samples', [], ['line_sample'])
add_tab('05 Ecosystem', [], ['line_substrate','line_ecosystem_function'])
add_tab('06 Human impact', [], ['line_impact'])
add_tab('07 Media and comments', ['technical_assessment','general_comments',
                                  'record_status'], ['line_attachment'])
v.setEditFormConfig(config)

layer['station_point'].setDisplayExpression('"station_id"')
layer['video_line'].setDisplayExpression('"station_id"')

if not p.write():
    raise RuntimeError('QGIS could not save ' + p.fileName())
print('SUCCESS:', p.fileName())
print('Loaded tables:', len(layer), 'Relationships:', len(relations))
print('NOTE: inspect relations and dropdowns in QGIS before QField deployment.')
