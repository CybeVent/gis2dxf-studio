import os
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
from backend_cli.engine import inspect_files, run_batch_export

root = tk.Tk()
root.withdraw()

# 1. Pick ONE or MULTIPLE GIS files (Ctrl+Click or Shift+Click)
input_paths = filedialog.askopenfilenames(
    title="Select One or More GIS Files to Merge & Convert to DXF",
    filetypes=[
        ("Supported GIS Files", "*.kmz *.kml *.gpkg *.shp *.geojson"),
        ("All Files", "*.*"),
    ],
)

if not input_paths:
    print("Cancelled.")
    exit()

input_paths = list(input_paths)

# 2. Inspect layers & columns across all selected files
info = inspect_files(input_paths)
all_cols = []
for f_info in info["files"]:
    for lyr in f_info["layers"]:
        for col in lyr["columns"]:
            if col not in all_cols:
                all_cols.append(col)

# 3. Pick label column (applies to Points, Lines, AND Polygons)
col_hint = ", ".join(all_cols[:12]) if all_cols else "None found"
label_col = simpledialog.askstring(
    "Label Field",
    f"Selected {len(input_paths)} file(s).\nAvailable columns:\n{col_hint}\n\nEnter column name for text labels (or leave blank):",
)

# 4. Ask where to save the combined DXF
default_name = (
    f"{os.path.splitext(os.path.basename(input_paths[0]))[0]}_converted.dxf"
    if len(input_paths) == 1
    else "combined_gis_export.dxf"
)
output_path = filedialog.asksaveasfilename(
    title="Save Exported DXF As",
    initialdir=os.path.dirname(input_paths[0]),
    initialfile=default_name,
    defaultextension=".dxf",
    filetypes=[("AutoCAD DXF", "*.dxf")],
)

if not output_path:
    print("Cancelled.")
    exit()

result = run_batch_export(
    input_paths=input_paths,
    output_path=output_path,
    label_field=label_col.strip() if label_col else None,
    text_height=2.0,
)

messagebox.showinfo(
    "Batch Export Complete",
    f"Merged {len(input_paths)} file(s) into:\n{output_path}\n\n"
    f"CRS: {result['crs_used']}\n"
    f"Points: {result['summary']['points']} | "
    f"Polylines: {result['summary']['polylines']} | "
    f"Polygons: {result['summary']['polygons']} | "
    f"Labels: {result['summary']['labels']}",
)
