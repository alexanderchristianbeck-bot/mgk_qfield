import sqlite3
from pathlib import Path
from datetime import datetime
from qgis.core import QgsProject, QgsVectorLayer

project = QgsProject.instance()
layer = project.mapLayersByName('video_transect')[0]
if layer.isEditable():
    raise RuntimeError('Save edits and leave editing mode first.')
p = Path(layer.source().split('|')[0])
if not p.is_file() or p.suffix.lower() != '.gpkg':
    raise RuntimeError('Expected a local GeoPackage source.')

def migrate(p):
    with sqlite3.connect(str(p)) as c:
        c.execute('BEGIN IMMEDIATE')
        cols = {r[1] for r in c.execute('PRAGMA table_info(video_transect)')}
        for field in ('impact_group', 'impact_type'):
            if field not in cols:
                c.execute(f'ALTER TABLE video_transect ADD COLUMN {field} TEXT')
        for table, extra in [('ref_impact_group',''), ('ref_impact_type', ', group_code TEXT NOT NULL')]:
            c.execute(f'CREATE TABLE IF NOT EXISTS {table} (fid INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, label TEXT NOT NULL{extra})')
            c.execute('INSERT OR IGNORE INTO gpkg_contents (table_name,data_type,identifier,description) VALUES (?, ?, ?, ?)', (table,'attributes',table,'Illustrative prototype vocabulary'))
        c.executemany('INSERT OR IGNORE INTO ref_impact_group (code,label) VALUES (?,?)', [('fishing','Fishing activity'),('litter','Marine litter'),('infrastructure','Infrastructure'),('none','No observed impact')])
        c.executemany('INSERT OR IGNORE INTO ref_impact_type (code,label,group_code) VALUES (?,?,?)', [('trawl','Trawl marks','fishing'),('gear','Lost fishing gear','fishing'),('longline','Longlines','fishing'),('plastic','Plastic','litter'),('metal','Metal','litter'),('other_litter','Other litter','litter'),('cable','Cables','infrastructure'),('pipeline','Pipelines','infrastructure'),('anchor','Anchors','infrastructure'),('none','None','none')])
        if c.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise RuntimeError('Integrity check failed')

backup = p.with_name(p.stem + '_backup_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.gpkg')
with sqlite3.connect(str(p)) as src, sqlite3.connect(str(backup)) as dst:
    src.backup(dst)
migrate(p)
layer.reload()
layer.updateFields()
for name in ('ref_impact_group','ref_impact_type'):
    if not project.mapLayersByName(name):
        ref = QgsVectorLayer(str(p) + '|layername=' + name, name, 'ogr')
        if not ref.isValid():
            raise RuntimeError('Cannot load ' + name)
        ref.setReadOnly(True)
        project.addMapLayer(ref)
print('PASS: database migration completed. Backup:', backup)
print('Save and reopen the QGIS project if the new fields are not visible.')
