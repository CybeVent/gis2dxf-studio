import sys
import os
import json
import zipfile
import tempfile
import argparse
import logging
import traceback
import geopandas as gpd
from shapely.geometry import Point, LineString, MultiLineString, Polygon, MultiPolygon

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)
from core.dxf_builder import build_dxf_from_features

LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "gis2dxf_studio.log")

logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

def emit_progress(percent: float, message: str, stream: bool):
    logging.info(f"PROGRESS {int(percent * 100)}%: {message}")
    if stream:
        print(json.dumps({"type": "progress", "percent": round(percent, 2), "message": message}), flush=True)

def resolve_input_file(input_path: str) -> str:
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"File not found: {input_path}")
    if input_path.lower().endswith(".kmz"):
        temp_dir = tempfile.mkdtemp(prefix="gis2dxf_")
        with zipfile.ZipFile(input_path, "r") as z:
            z.extractall(temp_dir)
            for root, _, files in os.walk(temp_dir):
                for file in files:
                    if file.lower().endswith(".kml"):
                        return os.path.join(root, file)
        raise ValueError("No .kml file found inside the .kmz archive.")
    return input_path

def inspect_files(input_paths: list[str]) -> dict:
    logging.info(f"Inspecting {len(input_paths)} file(s): {input_paths}")
    all_files = []
    for path in input_paths:
        working_path = resolve_input_file(path)
        layers_df = gpd.list_layers(working_path)
        details = []
        for _, lyr_row in layers_df.iterrows():
            lyr = lyr_row["name"]
            gdf = gpd.read_file(working_path, layer=lyr, rows=5)
            details.append({
                "layer_name": lyr,
                "columns": [c for c in gdf.columns if c != "geometry"],
                "geometry_types": gdf.geometry.geom_type.dropna().unique().tolist(),
                "crs": str(gdf.crs) if gdf.crs else "Unknown",
            })
        all_files.append({"file": os.path.basename(path), "path": path, "layers": details})
    return {"type": "result", "status": "success", "log_file": LOG_FILE, "files": all_files}
def run_batch_export(input_paths: list[str], output_path: str, selected_layers=None, label_field=None, layer_field=None, text_height=2.5, target_epsg=None, stream=False) -> dict:
    logging.info(f"Starting batch export -> {output_path} | label={label_field} | layer={layer_field}")
    standardized_features = []
    master_crs = f"EPSG:{target_epsg}" if target_epsg else None
    total_files = len(input_paths)

    for idx, path in enumerate(input_paths):
        file_name = os.path.basename(path)
        file_stem = os.path.splitext(file_name)[0]
        base_pct = (idx / total_files) * 0.80
        emit_progress(base_pct, f"Loading {file_name}...", stream)

        working_path = resolve_input_file(path)
        available_layers = gpd.list_layers(working_path)["name"].tolist()
        layers_to_process = selected_layers if selected_layers else available_layers

        for lyr in layers_to_process:
            if lyr not in available_layers:
                continue
            gdf = gpd.read_file(working_path, layer=lyr)
            row_count = len(gdf)
            if gdf.empty:
                continue

            if master_crs:
                if gdf.crs:
                    gdf = gdf.to_crs(master_crs)
            elif gdf.crs and gdf.crs.is_geographic:
                master_crs = gdf.estimate_utm_crs()
                gdf = gdf.to_crs(master_crs)
            elif gdf.crs:
                master_crs = gdf.crs

            default_layer = file_stem if len(available_layers) == 1 else f"{file_stem}_{lyr}"
            geoms = gdf.geometry.tolist()
            labels = gdf[label_field].tolist() if (label_field and label_field in gdf.columns) else [None] * row_count
            layers_col = gdf[layer_field].tolist() if (layer_field and layer_field in gdf.columns) else [default_layer] * row_count

            for geom, label_val, raw_lyr in zip(geoms, labels, layers_col):
                if geom is None or geom.is_empty:
                    continue
                cad_layer = str(raw_lyr) if raw_lyr is not None else default_layer

                if isinstance(geom, Point):
                    standardized_features.append({"geom_type": "Point", "coords": [(geom.x, geom.y)], "cad_layer": cad_layer, "label": label_val})
                elif isinstance(geom, (LineString, MultiLineString)):
                    lines = [geom] if isinstance(geom, LineString) else list(geom.geoms)
                    for line in lines:
                        standardized_features.append({"geom_type": "LineString", "coords": [(pt[0], pt[1]) for pt in line.coords], "cad_layer": cad_layer, "label": label_val})
                elif isinstance(geom, (Polygon, MultiPolygon)):
                    polys = [geom] if isinstance(geom, Polygon) else list(geom.geoms)
                    for poly in polys:
                        rep_pt = poly.representative_point()
                        standardized_features.append({"geom_type": "Polygon", "coords": [(pt[0], pt[1]) for pt in poly.exterior.coords], "cad_layer": cad_layer, "label": label_val, "label_point": (rep_pt.x, rep_pt.y)})

    emit_progress(0.85, f"Writing {len(standardized_features)} CAD entities to DXF...", stream)
    summary = build_dxf_from_features(standardized_features, output_path, text_height=text_height)
    logging.info(f"Export complete: {summary}")
    emit_progress(1.0, "Done!", stream)

    return {"type": "result", "status": "success", "output_file": output_path, "log_file": LOG_FILE, "crs_used": str(master_crs) if master_crs else "Local/Unprojected", "summary": summary}

def main():
    parser = argparse.ArgumentParser(description="GIS2DXF Backend CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    p_inspect = subparsers.add_parser("inspect")
    p_inspect.add_argument("--input", nargs="+", required=True)
    p_export = subparsers.add_parser("export")
    p_export.add_argument("--input", nargs="+", required=True)
    p_export.add_argument("--output", required=True)
    p_export.add_argument("--layers", nargs="*")
    p_export.add_argument("--label-field")
    p_export.add_argument("--layer-field")
    p_export.add_argument("--text-height", type=float, default=2.5)
    p_export.add_argument("--epsg", type=int)
    p_export.add_argument("--stream", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "inspect":
            res = inspect_files(args.input)
        else:
            res = run_batch_export(args.input, args.output, args.layers, args.label_field, args.layer_field, args.text_height, args.epsg, args.stream)
        print(json.dumps(res), flush=True)
    except Exception as e:
        logging.error(f"FATAL ERROR:\n{traceback.format_exc()}")
        print(json.dumps({"type": "error", "status": "error", "message": str(e), "log_file": LOG_FILE}), file=sys.stderr, flush=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
