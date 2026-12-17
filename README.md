<p align="center">
  <img src="assets/logo.svg" width="110" alt="GIS2DXF Studio Logo" />
</p>

<h1 align="center">GIS2DXF Studio</h1>

<p align="center">
  An open-source, cross-platform GIS-to-CAD conversion suite that batch-exports <strong>KMZ, KML, Shapefile, GeoPackage, and GeoJSON</strong> layers into cleanly projected <strong>AutoCAD R2010 DXF</strong> files.
</p>

---

## Key Features

- **Multi-Format & Batch Merging:** Select one or multiple `.kmz`, `.kml`, `.gpkg`, `.shp`, and `.geojson` files at once and merge them into a unified CAD drawing while keeping each source file or sublayer on its own color-coded CAD layer.
- **2D Lightweight Polylines (`LWPOLYLINE`):** Exports line and polygon boundaries as clean 2D CAD polylines for effortless snapping, trimming, and offsetting.
- **Smart Text Anchoring:**
  - **Points:** Anchors text labels cleanly beside point features.
  - **Lines:** Computes segment midpoints and aligns text rotation upright along the line direction.
  - **Polygons:** Places middle-centered labels strictly inside polygon boundaries (`representative_point`).
- **Automatic Metric UTM Reprojection:** Detects geographic coordinates (`EPSG:4326`) and locks batch exports onto a shared metric UTM zone (or a custom target EPSG code) so CAD measurements match real-world meters.
- **Dual Frontends, Shared Core:** Includes both a **Flutter Desktop App** (Linux, Windows, macOS) and a **1-Click QGIS Plugin**, powered by the same zero-dependency Python DXF builder.

---

## Project Architecture

```text
gis2dxf-studio/
├── core/                  # Pure Python + ezdxf CAD builder (shared by desktop & QGIS)
│   └── dxf_builder.py
├── backend_cli/           # GeoPandas / Pyogrio CLI engine with JSON progress streaming
│   └── engine.py
├── frontend/              # Flutter Material 3 cross-platform desktop UI
├── qgis_plugin/           # Native PyQGIS plugin wrapper
└── assets/                # Vector and PNG application icons
```

---

## Quick Start (Desktop App)

### 1. Python Backend Setup
```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install geopandas pyogrio ezdxf pyproj shapely
```

### 2. Run or Build the Flutter Desktop UI
```bash
cd frontend
flutter pub get

# Run in development mode
flutter run -d linux

# Or compile a standalone Linux release binary
flutter build linux --release
```

---

## QGIS Plugin Installation

1. Package the plugin (bundling `ezdxf` into `vendor/`):
   ```bash
   SITE_PKGS=\$(find venv/lib -name "site-packages" | head -n 1)
   for pkg in ezdxf pyparsing typing_extensions fontTools; do
     cp -r "\(SITE_PKGS/\)pkg" qgis_plugin/gis2dxf_studio/vendor/ 2>/dev/null || true
   done
   cd qgis_plugin && zip -r ../gis2dxf_qgis_plugin.zip gis2dxf_studio -x "*__pycache__*" && cd ..
   ```
2. Open **QGIS** → **Plugins** → **Manage and Install Plugins** → **Install from ZIP**.
3. Select `gis2dxf_qgis_plugin.zip` and click **Install Plugin**.

---

## License

Open-source under the MIT License.
