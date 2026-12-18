import os
import sys
import math

PLUGIN_ROOT = os.path.dirname(__file__)
VENDOR_DIR = os.path.join(PLUGIN_ROOT, "vendor")
if VENDOR_DIR not in sys.path:
    sys.path.insert(0, VENDOR_DIR)
if PLUGIN_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ROOT)

from qgis.PyQt.QtCore import Qt
CHECKED_STATE = Qt.CheckState.Checked if hasattr(Qt, 'CheckState') else CHECKED_STATE
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QAction, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QDoubleSpinBox, QPushButton, QFileDialog, QMessageBox, QListWidget, QListWidgetItem
)
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsWkbTypes, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform
)
from core.dxf_builder import build_dxf_from_features

class Gis2DxfDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("GIS2DXF Studio — Export to CAD DXF")
        self.resize(480, 420)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("1. Select Active Vector Layers to Export:"))
        self.layer_list = QListWidget()
        self.layers = [
            lyr for lyr in QgsProject.instance().mapLayers().values()
            if isinstance(lyr, QgsVectorLayer)
        ]
        for lyr in self.layers:
            item = QListWidgetItem(f"{lyr.name()} ({lyr.featureCount()} features)")
            item.setCheckState(CHECKED_STATE)
            self.layer_list.addItem(item)
        layout.addWidget(self.layer_list)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Label Field:"))
        self.label_combo = QComboBox()
        self.label_combo.addItem("None", None)
        fields = sorted({f.name() for lyr in self.layers for f in lyr.fields()})
        for fname in fields:
            self.label_combo.addItem(fname, fname)
        row1.addWidget(self.label_combo)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("CAD Layer Field:"))
        self.cad_layer_combo = QComboBox()
        self.cad_layer_combo.addItem("Default (QGIS Layer Name)", None)
        for fname in fields:
            self.cad_layer_combo.addItem(fname, fname)
        row2.addWidget(self.cad_layer_combo)
        layout.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("CAD Text Height (m):"))
        self.height_spin = QDoubleSpinBox()
        self.height_spin.setRange(0.1, 500.0)
        self.height_spin.setValue(2.0)
        row3.addWidget(self.height_spin)
        layout.addLayout(row3)

        self.export_btn = QPushButton("Export to DXF...")
        self.export_btn.clicked.connect(self.run_export)
        layout.addWidget(self.export_btn)
    def _estimate_utm_crs(self, layer: QgsVectorLayer) -> QgsCoordinateReferenceSystem:
        extent = layer.extent()
        lon = (extent.xMinimum() + extent.xMaximum()) / 2.0
        lat = (extent.yMinimum() + extent.yMaximum()) / 2.0
        zone = int(math.floor((lon + 180.0) / 6.0) + 1)
        epsg = (32600 + zone) if lat >= 0 else (32700 + zone)
        return QgsCoordinateReferenceSystem(f"EPSG:{epsg}")

    def run_export(self):
        selected = [
            self.layers[i] for i in range(self.layer_list.count())
            if self.layer_list.item(i).checkState() == CHECKED_STATE
        ]
        if not selected:
            QMessageBox.warning(self, "No Layers", "Please check at least one vector layer.")
            return

        out_path, _ = QFileDialog.getSaveFileName(self, "Save DXF File", "qgis_export.dxf", "AutoCAD DXF (*.dxf)")
        if not out_path:
            return
        if not out_path.lower().endswith(".dxf"):
            out_path += ".dxf"

        label_field = self.label_combo.currentData()
        cad_layer_field = self.cad_layer_combo.currentData()
        text_height = self.height_spin.value()

        target_crs = None
        features_out = []

        for lyr in selected:
            src_crs = lyr.crs()
            if target_crs is None:
                target_crs = self._estimate_utm_crs(lyr) if src_crs.isGeographic() else src_crs
            xform = QgsCoordinateTransform(src_crs, target_crs, QgsProject.instance())

            for feat in lyr.getFeatures():
                geom = feat.geometry()
                if not geom or geom.isNull() or geom.isEmpty():
                    continue
                geom.transform(xform)

                cad_lyr = str(feat[cad_layer_field]) if (cad_layer_field and feat[cad_layer_field] is not None) else lyr.name()
                lbl_val = feat[label_field] if label_field else None
                flat_type = QgsWkbTypes.flatType(geom.wkbType())

                if flat_type in (QgsWkbTypes.Type.Point, QgsWkbTypes.Type.MultiPoint):
                    pts = [geom.asPoint()] if flat_type == QgsWkbTypes.Type.Point else geom.asMultiPoint()
                    for p in pts:
                        features_out.append({"geom_type": "Point", "coords": [(p.x(), p.y())], "cad_layer": cad_lyr, "label": lbl_val})
                elif flat_type in (QgsWkbTypes.Type.LineString, QgsWkbTypes.Type.MultiLineString):
                    lines = [geom.asPolyline()] if flat_type == QgsWkbTypes.Type.LineString else geom.asMultiPolyline()
                    for line in lines:
                        features_out.append({"geom_type": "LineString", "coords": [(p.x(), p.y()) for p in line], "cad_layer": cad_lyr, "label": lbl_val})
                elif flat_type in (QgsWkbTypes.Type.Polygon, QgsWkbTypes.Type.MultiPolygon):
                    polys = [geom.asPolygon()] if flat_type == QgsWkbTypes.Type.Polygon else geom.asMultiPolygon()
                    for poly in polys:
                        if poly:
                            pt_in = geom.pointOnSurface().asPoint()
                            features_out.append({"geom_type": "Polygon", "coords": [(p.x(), p.y()) for p in poly[0]], "cad_layer": cad_lyr, "label": lbl_val, "label_point": (pt_in.x(), pt_in.y())})

        summary = build_dxf_from_features(features_out, out_path, text_height=text_height)
        QMessageBox.information(self, "Export Complete", f"Saved to {out_path}\nCRS: {target_crs.authid()}\nSummary: {summary}")
        self.accept()

class Gis2DxfPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon = QIcon(os.path.join(PLUGIN_ROOT, "icon.png"))
        self.action = QAction(icon, "GIS2DXF Studio", self.iface.mainWindow())
        self.action.triggered.connect(lambda: Gis2DxfDialog(self.iface.mainWindow()).exec())
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu("&GIS2DXF Studio", self.action)

    def unload(self):
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginVectorMenu("&GIS2DXF Studio", self.action)
