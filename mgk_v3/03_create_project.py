# -*- coding: utf-8 -*-
"""MGK v3 batch 03: create a simple portable QGIS project."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mgk_common import DATABASE, PROJECT, TABLES, get_layers, guard_active_project, save_project, mark
from qgis.core import (QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem,
                       QgsReferencedRectangle, QgsRectangle, QgsLineSymbol,
                       QgsRendererCategory, QgsCategorizedSymbolRenderer)

def main():
    guard_active_project()
    if PROJECT.exists():
        raise FileExistsError(f"Project exists; batch 03 is creation-only: {PROJECT}")
    if not DATABASE.is_file():
        raise FileNotFoundError("Run batches 01 and 02 first")
    p = QgsProject()
    p.setTitle("Marine Grunnkart – video transects")
    p.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    root = p.layerTreeRoot()
    data = root.addGroup("Field data")
    refs = root.addGroup("Reference tables")
    for name in TABLES:
        layer = QgsVectorLayer(f"{DATABASE}|layername={name}", name, "ogr")
        if not layer.isValid():
            raise RuntimeError(f"Invalid layer {name}")
        p.addMapLayer(layer, False)
        (data if name == "video_transect" else refs).addLayer(layer)
        if name != "video_transect":
            if layer.featureCount() == 0:
                raise RuntimeError(f"Reference {name} is empty: run batch 02")
            layer.setReadOnly(True)
    layers = get_layers(p)
    refs.setExpanded(False)
    refs.setItemVisibilityChecked(False)
    data.setExpanded(True)
    line = layers["video_transect"]
    line.setDisplayExpression("""concat(coalesce("cruise_number", 'No cruise'), ' / ',
        coalesce("station_id", 'New station'), ' / ', coalesce(to_string("replicate_number"), '–'))""")
    # Status styling makes open and completed registrations distinguishable.
    categories = []
    for code, label, color in [("draft", "Draft", "#d97706"), ("finalized", "Finalized", "#167d76"),
                                (None, "Other / unknown", "#747474")]:
        symbol = QgsLineSymbol.createSimple({"line_color": color, "line_width": "0.65"})
        categories.append(QgsRendererCategory(code, symbol, label))
    line.setRenderer(QgsCategorizedSymbolRenderer("status", categories))
    # An initial overview of the Norwegian coast; no network dependency.
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(
        QgsRectangle(4, 57, 32, 71), p.crs()))
    mark(p, 3)
    save_project(p, new=True)
    print(f"PASS 03: {PROJECT} (3 layers, 2 groups; relative paths)")

if __name__ == "__main__":
    main()
