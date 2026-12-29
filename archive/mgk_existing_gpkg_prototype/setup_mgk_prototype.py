"""MGK QField prototype: configure existing GeoPackage, preserve historical data.
Run in QGIS Python Console. QGIS 3.x. No schema edits or data migration.
"""
from pathlib import Path
from qgis.core import (QgsProject, QgsVectorLayer, QgsEditorWidgetSetup,
                       QgsRelation, QgsDefaultValue)

ROOT = Path.home().joinpath('Documents', 'data', 'Marine_Grunnkart', 'mgk_qfield', 'marine_grunnkart_qfield')
GPKG = ROOT / 'mgk_qfield_v1.gpkg'
OUTPUT = ROOT / 'mgk_qfield_prototype.qgz'  # never overwrites mgk_qfield_v1.qgz

SPATIAL = ('video_line', 'station_point')
DATA = ('survey', 'line_classification', 'line_substrate', 'line_impact',
        'line_sample', 'line_attachment')
LOOKUPS = {
    'survey': {'vessel_code':'ref_vessel', 'region_code':'ref_region'},
    'video_line': {'rov_code':'ref_rov', 'transponder_code':'ref_transponder',
                   'position_source_code':'ref_position_source',
                   'position_accuracy_code':'ref_position_accuracy'},
    'line_classification': {
        'major_type_1':'ref_nin_major_type', 'major_type_2':'ref_nin_major_type',
        'major_type_3':'ref_nin_major_type', 'exposure_code':'ref_exposure',
        'fine_material_code':'ref_fine_material',
        'biological_cover_code':'ref_biological_cover',
        'megafauna_density_code':'ref_megafauna_density',
        'fish_abundance_code':'ref_fish_abundance',
        'heterogeneity_code':'ref_heterogeneity',
        'dominant_taxon_code':'ref_taxon', 'secondary_taxon_code':'ref_taxon'},
    'line_substrate': {'code':'ref_substrate'},
    'line_impact': {'impact_code':'ref_impact_type',
                    'severity_code':'ref_impact_severity'},
}
RELATIONS = (
    ('survey','survey_uuid','video_line','survey_uuid'),
    ('video_line','line_uuid','line_classification','line_uuid'),
    ('video_line','line_uuid','line_substrate','line_uuid'),
    ('video_line','line_uuid','line_impact','line_uuid'),
    ('video_line','line_uuid','line_sample','line_uuid'),
    ('video_line','line_uuid','line_attachment','line_uuid'),
)


def run():
    if not GPKG.is_file():
        raise FileNotFoundError('Existing GeoPackage not found: ' + str(GPKG))
    if OUTPUT.exists():
        raise FileExistsError('Prototype project exists; refusing to overwrite: ' + str(OUTPUT))
    p = QgsProject.instance()
    if p.isDirty():
        raise RuntimeError('Save or discard changes in the current QGIS project first.')

    # Validate all layers and required fields before changing the QGIS project.
    names = tuple(dict.fromkeys(SPATIAL + DATA + tuple(
        ref for fields in LOOKUPS.values() for ref in fields.values())))
    layers = {}
    for name in names:
        layer = QgsVectorLayer(str(GPKG) + '|layername=' + name, name, 'ogr')
        if not layer.isValid():
            raise RuntimeError('Cannot open GeoPackage table: ' + name)
        layers[name] = layer
    for table, fields in LOOKUPS.items():
        for field, ref in fields.items():
            if layers[table].fields().indexFromName(field) < 0:
                raise RuntimeError('Missing lookup field: ' + table + '.' + field)
            for required in ('code', 'label_en'):
                if layers[ref].fields().indexFromName(required) < 0:
                    raise RuntimeError('Missing reference field: ' + ref + '.' + required)
    for parent, pk, child, fk in RELATIONS:
        if layers[parent].fields().indexFromName(pk) < 0:
            raise RuntimeError('Missing relation key: ' + parent + '.' + pk)
        if layers[child].fields().indexFromName(fk) < 0:
            raise RuntimeError('Missing relation key: ' + child + '.' + fk)

    p.clear()
    p.setFileName(str(OUTPUT))
    root = p.layerTreeRoot()
    for title, table_names in (
        ('01 Survey map', SPATIAL),
        ('02 Observations', DATA),
        ('03 Lookup tables', tuple(n for n in names if n not in SPATIAL + DATA)),
    ):
        group = root.addGroup(title)
        for name in table_names:
            p.addMapLayer(layers[name], False)
            node = group.addLayer(layers[name])
            node.setItemVisibilityChecked(name in SPATIAL)
        group.setExpanded(title == '01 Survey map')

    for table, fields in LOOKUPS.items():
        for field, ref in fields.items():
            layers[table].setEditorWidgetSetup(
                layers[table].fields().indexFromName(field),
                QgsEditorWidgetSetup('ValueRelation', {
                    'Layer': layers[ref].id(), 'Key': 'code',
                    'Value': 'label_en', 'AllowNull': True,
                    'AllowMulti': False, 'OrderByValue': True,
                    'UseCompleter': False,
                })
            )

    # QGIS relations only. Form tabs and relation widgets are configured in GUI.
    for parent, pk, child, fk in RELATIONS:
        rel = QgsRelation()
        rel.setId('mgk_' + parent + '_' + child)
        rel.setName(child.replace('_', ' ').title())
        rel.setReferencedLayer(layers[parent].id())
        rel.setReferencingLayer(layers[child].id())
        rel.addFieldPair(fk, pk)
        if not rel.isValid():
            raise RuntimeError('Invalid relationship: ' + parent + ' -> ' + child)
        p.relationManager().addRelation(rel)

    for table, field in (('video_line','line_uuid'), ('survey','survey_uuid'),
                         ('line_attachment','attachment_uuid')):
        layer = layers[table]
        idx = layer.fields().indexFromName(field)
        if idx >= 0:
            layer.setDefaultValueDefinition(idx, QgsDefaultValue('uuid()'))

    # Avoid mutating source geometry and source fields. Existing historical
    # rows with null line geometry remain unchanged and are still in table.
    if not p.write():
        raise RuntimeError('QGIS could not save: ' + str(OUTPUT))
    print('SUCCESS:', OUTPUT)
    print('Loaded layers:', len(layers), 'Relationships:', len(RELATIONS))
    print('Source GeoPackage unchanged:', GPKG)
    print('NEXT: configure form tabs manually; see README.')

if __name__ == '__main__':
    run()
