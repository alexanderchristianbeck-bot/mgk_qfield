"""Run in QGIS 3.x Python Console. Creates only a new GeoPackage line layer.
Does not alter the existing mgk_qfield_v1.gpkg or existing project.
"""
from pathlib import Path
from qgis.core import (QgsProject, QgsVectorLayer, QgsField,
                       QgsVectorFileWriter, QgsCoordinateReferenceSystem)
from qgis.PyQt.QtCore import QVariant

ROOT = Path.home().joinpath('Documents', 'data', 'Marine_Grunnkart', 'mgk_qfield', 'marine_grunnkart_qfield')
DEST = ROOT / 'mgk_transect_mvp.gpkg'
LAYER_NAME = 'transect_mvp'

if not ROOT.is_dir():
    raise RuntimeError('Project directory not found: ' + str(ROOT))
if DEST.exists():
    raise RuntimeError('File already exists; refusing to overwrite: ' + str(DEST))

# EPSG:4326: coordinates are stored in WGS84; GPS positioning in QField.
mem = QgsVectorLayer('LineString?crs=EPSG:4326', LAYER_NAME, 'memory')
if not mem.isValid():
    raise RuntimeError('Cannot create temporary line layer')
fields = [
    ('transect_id', QVariant.String),
    ('cruise_id', QVariant.String),
    ('station_id', QVariant.String),
    ('survey_date', QVariant.Date),
    ('start_time', QVariant.DateTime),
    ('end_time', QVariant.DateTime),
    ('nin_type', QVariant.String),
    ('substrate', QVariant.String),
    ('depth_start_m', QVariant.Double),
    ('depth_end_m', QVariant.Double),
    ('position_method', QVariant.String),
    ('comments', QVariant.String),
    ('status', QVariant.String),
]
if not mem.dataProvider().addAttributes([QgsField(n, t) for n, t in fields]):
    raise RuntimeError('Could not add fields')
mem.updateFields()

options = QgsVectorFileWriter.SaveVectorOptions()
options.driverName = 'GPKG'
options.layerName = LAYER_NAME
options.fileEncoding = 'UTF-8'
result = QgsVectorFileWriter.writeAsVectorFormatV3(
    mem, str(DEST), QgsProject.instance().transformContext(), options)
if result[0] != QgsVectorFileWriter.NoError:
    raise RuntimeError('GeoPackage write failed: ' + str(result))

layer = QgsVectorLayer(str(DEST) + '|layername=' + LAYER_NAME, LAYER_NAME, 'ogr')
if not layer.isValid():
    raise RuntimeError('GeoPackage created but layer could not be loaded')
QgsProject.instance().addMapLayer(layer)
print('SUCCESS:', DEST)
print('Layer:', LAYER_NAME, '| Geometry: LineString | CRS: EPSG:4326')
print('Next: configure the attribute form manually; save the project as mgk_transect_mvp.qgz')
