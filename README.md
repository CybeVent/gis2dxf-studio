<p align="center">
  <img src="assets/logo.svg" width="110" alt="GIS2DXF Studio Logo" />
</p>

<h1 align="center">GIS2DXF Studio</h1>

<p align="center">
  An open-source, cross-platform GIS-to-CAD conversion suite and QGIS plugin that exports <strong>KMZ, KML, Shapefile, GeoPackage, and GeoJSON</strong> layers into cleanly projected <strong>AutoCAD R2010 DXF</strong> drawings.
</p>

---

## Downloads (No Python or CAD License Required)

Grab the latest standalone builds from the **[GitHub Releases](../../releases)** page:

| Platform | Package | Notes |
| :--- | :--- | :--- |
| **Linux (x64)** | `GIS2DXF-Studio-Linux-x64.AppImage` | `chmod +x` and run on any distro |
| **Windows (x64)** | `GIS2DXF-Studio-Windows-x64.zip` | Extract and run `GIS2DXF-Studio.exe` |
| **macOS** | `GIS2DXF-Studio-macOS.dmg` | Drag **GIS2DXF Studio.app** to Applications |
| **QGIS (3.22 – 4.x)** | `gis2dxf_qgis_plugin.zip` | Install via *Plugins → Install from ZIP* |

---

## Key Features

- **Multi-Format Batch Merging:** Combine multiple `.kmz`, `.kml`, `.gpkg`, `.shp`, and `.geojson` files into one unified `.dxf` while keeping each file or sublayer on its own color-coded CAD layer.
- **Clean 2D Lightweight Polylines (`LWPOLYLINE`):** Exports lines and polygons as flat 2D CAD polylines ready for snapping, trimming, and offsetting in AutoCAD, BricsCAD, LibreCAD, or QCAD.
- **Smart CAD Text Anchoring:**
  - **Points:** Places text labels cleanly beside point coordinates.
  - **Lines:** Computes segment midpoints and rotates text upright along the line angle.
  - **Polygons:** Anchors middle-centered labels strictly inside polygon boundaries (`representative_point`).
- **Automatic Metric UTM Reprojection:** Detects geographic coordinates (`EPSG:4326`) and locks batch exports onto a shared metric UTM zone (or custom EPSG code) so CAD measurements match real-world meters.
- **Dual Frontends, Shared Core:** Powered by a zero-dependency `ezdxf` core shared between the **Flutter Desktop App** and the **QGIS Plugin**.

---

## Project Architecture

```text
gis2dxf-studio/
├── core/                  # Pure Python + ezdxf CAD builder (shared by desktop & QGIS)
│   └── dxf_builder.py
├── backend_cli/           # GeoPandas / Pyogrio engine with live JSON progress streaming
│   └── engine.py
├── frontend/              # Flutter Material 3 desktop UI (Linux, Windows, macOS)
├── qgis_plugin/           # Native PyQGIS plugin (QGIS 3 & QGIS 4 / PyQt6 compatible)
├── assets/                # Vector SVG and PNG application icons
└── .github/workflows/     # Automated cross-platform release builds
```

---

## Installing the QGIS Plugin

1. Download `gis2dxf_qgis_plugin.zip` from **[Releases](../../releases)** (or install directly from the official QGIS Plugin Repository once approved).
2. Open **QGIS** → **Plugins** → **Manage and Install Plugins** → **Install from ZIP**.
3. Select `gis2dxf_qgis_plugin.zip` and click **Install Plugin**.
4. Click the **GIS2DXF Studio** icon on your toolbar (or under *Vector → GIS2DXF Studio*) to export active vector layers directly to `.dxf`.

---

## Building from Source

```bash
# 1. Set up Python environment
python3 -m venv venv
source venv/bin/activate
python -m pip install geopandas pyogrio ezdxf pyproj shapely

# 2. Run or build the Flutter desktop app
cd frontend
flutter pub get
flutter run -d linux
```

---

## License

Released under the [MIT License](LICENSE).
