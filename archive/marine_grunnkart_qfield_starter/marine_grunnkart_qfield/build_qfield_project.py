"""Run in QGIS Python Console: exec(open('/path/to/build_qfield_project.py', encoding='utf-8').read())
Requires QGIS 3.34+; builds a portable QField project alongside this script.
"""
from pathlib import Path
from qgis.core import (QgsProject, QgsVectorLayer, QgsEditorWidgetSetup,
    QgsAttributeEditorContainer, QgsAttributeEditorField, QgsRelation,
    QgsAttributeEditorRelation, QgsDefaultValue, QgsCoordinateReferenceSystem)
from qgis.PyQt.QtCore import QVariant

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'marine_grunnkart.gpkg'
assert DB.exists(), DB
p = QgsProject.instance()
p.clear()
p.setFileName(str(ROOT / 'marine_grunnkart.qgz'))
p.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
p.setFilePathStorage(QgsProject.FilePathType.Relative)

names = ['station_point','video_line','survey','line_classification','line_sample',
         'line_substrate','line_ecosystem_function','line_impact','line_attachment']
refs = ['ref_vessel','ref_region','ref_rov','ref_transponder','ref_position_source',
        'ref_position_accuracy','ref_nin_major_type','ref_exposure','ref_fine_material',
        'ref_substrate','ref_biological_cover','ref_megafauna_density',
        'ref_fish_abundance','ref_ecosystem_function','ref_heterogeneity',
        'ref_taxon','ref_impact_type','ref_impact_severity']
extra = ['ref_alias','migration_issue']
layer = {}
for name in names + refs + extra:
    v = QgsVectorLayer(f'{DB}|layername={name}', name, 'ogr')
    if not v.isValid():
        raise RuntimeError(f'Could not load {name} from {DB}')
    p.addMapLayer(v)
    layer[name] = v

# Readable names, hidden reference layers, and a small layer tree.
root = p.layerTreeRoot()
for name in refs + extra + ['survey','line_classification','line_sample',
                           'line_substrate','line_ecosystem_function','line_impact','line_attachment']:
    root.findLayer(layer[name].id()).setItemVisibilityChecked(False)
root.findLayer(layer['video_line'].id()).setItemVisibilityChecked(True)
root.findLayer(layer['station_point'].id()).setItemVisibilityChecked(True)

# Preserve the exact source codes in the database; only display labels change.
def lookup(table, field, reference):
    v = layer[table]
    idx = v.fields().indexFromName(field)
    if idx < 0:
        return
    v.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueRelation', {
        'Layer': layer[reference].id(), 'Key': 'code', 'Value': 'label_en',
        'AllowNull': True, 'AllowMulti': False, 'OrderByValue': True,
        'FilterExpression': '"active" = 1', 'UseCompleter': False
    }))

for field, ref in {
    'rov_code':'ref_rov', 'transponder_code':'ref_transponder',
    'position_source_code':'ref_position_source',
    'position_accuracy_code':'ref_position_accuracy'
}.items(): lookup('video_line',field,ref)
for field,ref in {
    'major_type_1':'ref_nin_major_type', 'major_type_2':'ref_nin_major_type',
    'major_type_3':'ref_nin_major_type', 'exposure_code':'ref_exposure',
    'fine_material_code':'ref_fine_material',
    'biological_cover_code':'ref_biological_cover',
    'megafauna_density_code':'ref_megafauna_density',
    'fish_abundance_code':'ref_fish_abundance',
    'heterogeneity_code':'ref_heterogeneity',
    'dominant_taxon_code':'ref_taxon','secondary_taxon_code':'ref_taxon'
}.items(): lookup('line_classification',field,ref)
for table, field, ref in [
    ('survey','vessel_code','ref_vessel'),('survey','region_code','ref_region'),
    ('line_substrate','code','ref_substrate'),
    ('line_ecosystem_function','code','ref_ecosystem_function'),
    ('line_impact','impact_code','ref_impact_type'),
    ('line_impact','severity_code','ref_impact_severity')
]: lookup(table,field,ref)

# Child tables connect to video_line via immutable UUIDs, not station labels.
relations = {}
for child, childkey, parent, parentkey in [
    ('line_classification','line_uuid','video_line','line_uuid'),
    ('line_sample','line_uuid','video_line','line_uuid'),
    ('line_substrate','line_uuid','video_line','line_uuid'),
    ('line_ecosystem_function','line_uuid','video_line','line_uuid'),
    ('line_impact','line_uuid','video_line','line_uuid'),
    ('line_attachment','line_uuid','video_line','line_uuid'),
    ('video_line','survey_uuid','survey','survey_uuid')
]:
    r = QgsRelation()
    r.setId(f'{parent}_{child}')
    r.setName(child.replace('_',' ').title())
    r.setReferencedLayer(layer[parent].id())
    r.setReferencingLayer(layer[child].id())
    r.addFieldPair(childkey,parentkey)
    if not r.isValid():
        raise RuntimeError(f'Invalid QGIS relation: {parent} -> {child}')
    p.relationManager().addRelation(r)
    relations[child] = r

# UUIDs on new records; old Kobo UUIDs remain unchanged.
for table, key in [('video_line','line_uuid'),('survey','survey_uuid'),
                   ('line_attachment','attachment_uuid')]:
    v = layer[table]
    idx = v.fields().indexFromName(key)
    if idx >= 0:
        v.setDefaultValueDefinition(idx, QgsDefaultValue('uuid()', False))

# Tabbed QField form for the primary transect table.
v = layer['video_line']
config = v.editFormConfig()
config.setLayout(config.TabLayout)
config.clearTabs()

def tab(title, fields, children=()):
    t = QgsAttributeEditorContainer(title, None)
    t.setIsGroupBox(False)
    t.setColumnCount(1)
    for f in fields:
        i = v.fields().indexFromName(f)
        if i >= 0:
            t.addChildElement(QgsAttributeEditorField(f,i,t))
    for child in children:
        rel = relations[child]
        t.addChildElement(QgsAttributeEditorRelation(rel.name(),rel,t))
    config.addTab(t)

tab('01 Station', ['station_id','survey_uuid','p_number','attempt_number',
                   'toktlogger_event','rov_code','transponder_code','laser_distance_cm'])
tab('02 Position', ['start_datetime','end_datetime','start_lat','start_lon',
                     'end_lat','end_lon','start_depth_m','end_depth_m',
                     'start_accuracy_m','end_accuracy_m',
                     'position_source_code','position_accuracy_code'])
tab('03 NiN classification', [], ['line_classification'])
tab('04 Samples', [], ['line_sample'])
tab('05 Ecosystem', [], ['line_substrate','line_ecosystem_function'])
tab('06 Human impact', [], ['line_impact'])
tab('07 Media and comments', ['technical_assessment','general_comments',
                               'record_status'], ['line_attachment'])
v.setEditFormConfig(config)

# Use an existing station point as the primary map layer for historic records.
layer['station_point'].setDisplayExpression('"station_id"')
layer['video_line'].setDisplayExpression('"station_id"')

if not p.write():
    raise RuntimeError('QGIS project could not be saved')
print('Created:',p.fileName())
print('Loaded',len(layer),'GeoPackage layers/tables; configured',len(relations),'relations')
print('Next: inspect the form in QGIS, then package with QFieldSync or QFieldCloud.')
