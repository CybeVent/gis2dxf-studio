import math

try:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    ezdxf.options.load_fonts = False
    HAS_EZDXF = True
except ImportError:
    HAS_EZDXF = False

def sanitize_layer_name(name: str) -> str:
    if not name:
        return "DEFAULT_GIS"
    cleaned = "".join(c if c.isalnum() or c in "_-" else "_" for c in str(name))
    return cleaned[:255] if cleaned else "DEFAULT_GIS"

def calculate_segment_midpoint_and_angle(coords: list[tuple[float, float]]) -> tuple[float, float, float]:
    if len(coords) < 2:
        return coords[0][0], coords[0][1], 0.0
    seg_lengths = []
    total_length = 0.0
    for i in range(len(coords) - 1):
        dx = coords[i + 1][0] - coords[i][0]
        dy = coords[i + 1][1] - coords[i][1]
        length = math.hypot(dx, dy)
        seg_lengths.append(length)
        total_length += length
    if total_length == 0:
        return coords[0][0], coords[0][1], 0.0
    half_dist = total_length / 2.0
    accumulated = 0.0
    for i, length in enumerate(seg_lengths):
        if accumulated + length >= half_dist:
            ratio = (half_dist - accumulated) / length if length > 0 else 0.0
            x1, y1 = coords[i]
            x2, y2 = coords[i + 1]
            mx = x1 + ratio * (x2 - x1)
            my = y1 + ratio * (y2 - y1)
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if angle > 90.0 or angle < -90.0:
                angle += 180.0
            return mx, my, angle
        accumulated += length
    return coords[0][0], coords[0][1], 0.0

def _write_pure_python_dxf(features: list[dict], output_path: str, text_height: float) -> dict:
    """Zero-dependency AutoCAD R2000 (AC1015) DXF writer supporting LWPOLYLINE, POINT, and TEXT."""
    layers = {"0": 7, "LABELS": 2}
    color_idx = 1
    entities = []
    handle = 100
    stats = {"points": 0, "polylines": 0, "polygons": 0, "labels": 0}

    def next_handle():
        nonlocal handle
        handle += 1
        return f"{handle:X}"

    for feat in features:
        gtype = feat.get("geom_type")
        coords = feat.get("coords", [])
        if not coords:
            continue
        lyr = sanitize_layer_name(feat.get("cad_layer", "DEFAULT_GIS"))
        if lyr not in layers:
            layers[lyr] = color_idx if color_idx != 2 else 3
            color_idx = (color_idx % 6) + 1

        lbl = feat.get("label")
        lbl_str = str(lbl).strip() if lbl is not None and str(lbl).strip().lower() not in ("", "nan", "none") else None

        if gtype == "Point":
            x, y = coords[0][0], coords[0][1]
            entities.append(f"0\nPOINT\n5\n{next_handle()}\n100\nAcDbEntity\n8\n{lyr}\n100\nAcDbPoint\n10\n{x}\n20\n{y}\n30\n0.0")
            stats["points"] += 1
            if lbl_str:
                entities.append(f"0\nTEXT\n5\n{next_handle()}\n100\nAcDbEntity\n8\nLABELS\n100\nAcDbText\n10\n{x + text_height * 0.4}\n20\n{y + text_height * 0.4}\n30\n0.0\n40\n{text_height}\n1\n{lbl_str}\n100\nAcDbText")
                stats["labels"] += 1

        elif gtype in ("LineString", "Polygon"):
            is_closed = 1 if gtype == "Polygon" else 0
            pts = [(pt[0], pt[1]) for pt in coords]
            vtx_str = "\n".join(f"10\n{x}\n20\n{y}" for x, y in pts)
            entities.append(f"0\nLWPOLYLINE\n5\n{next_handle()}\n100\nAcDbEntity\n8\n{lyr}\n100\nAcDbPolyline\n90\n{len(pts)}\n70\n{is_closed}\n{vtx_str}")
            if gtype == "Polygon":
                stats["polygons"] += 1
                if lbl_str and feat.get("label_point"):
                    lx, ly = feat["label_point"]
                    entities.append(f"0\nTEXT\n5\n{next_handle()}\n100\nAcDbEntity\n8\nLABELS\n100\nAcDbText\n10\n{lx}\n20\n{ly}\n30\n0.0\n40\n{text_height}\n1\n{lbl_str}\n72\n1\n11\n{lx}\n21\n{ly}\n31\n0.0\n100\nAcDbText\n73\n2")
                    stats["labels"] += 1
            else:
                stats["polylines"] += 1
                if lbl_str:
                    mx, my, angle = calculate_segment_midpoint_and_angle(pts)
                    entities.append(f"0\nTEXT\n5\n{next_handle()}\n100\nAcDbEntity\n8\nLABELS\n100\nAcDbText\n10\n{mx}\n20\n{my + text_height * 0.3}\n30\n0.0\n40\n{text_height}\n1\n{lbl_str}\n50\n{angle}\n100\nAcDbText")
                    stats["labels"] += 1

    layer_entries = []
    for lname, cnum in layers.items():
        layer_entries.append(f"0\nLAYER\n5\n{next_handle()}\n100\nAcDbSymbolTableRecord\n100\nAcDbLayerTableRecord\n2\n{lname}\n70\n0\n62\n{cnum}\n6\nCONTINUOUS")

    dxf_content = (
        "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1015\n9\n$INSUNITS\n70\n6\n0\nENDSEC\n"
        f"0\nSECTION\n2\nTABLES\n0\nTABLE\n2\nLAYER\n5\n2\n100\nAcDbSymbolTable\n70\n{len(layers)}\n"
        + "\n".join(layer_entries)
        + "\n0\nENDTAB\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n"
        + "\n".join(entities)
        + "\n0\nENDSEC\n0\nEOF\n"
    )
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(dxf_content)
    return stats

def build_dxf_from_features(features: list[dict], output_path: str, text_height: float = 2.5) -> dict:
    if not HAS_EZDXF:
        return _write_pure_python_dxf(features, output_path, text_height)

    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    if "LABELS" not in doc.layers:
        doc.layers.add(name="LABELS", color=2)

    stats = {"points": 0, "polylines": 0, "polygons": 0, "labels": 0}
    color_index = 1

    for feat in features:
        gtype = feat.get("geom_type")
        coords = feat.get("coords", [])
        if not coords:
            continue
        layer_name = sanitize_layer_name(feat.get("cad_layer", "DEFAULT_GIS"))
        if layer_name not in doc.layers:
            aci_color = color_index if color_index != 2 else 3
            doc.layers.add(name=layer_name, color=aci_color)
            color_index = (color_index % 6) + 1

        label = feat.get("label")
        label_str = str(label).strip() if label is not None and str(label).strip().lower() not in ("", "nan", "none") else None

        if gtype == "Point":
            x, y = coords[0][0], coords[0][1]
            msp.add_point((x, y), dxfattribs={"layer": layer_name})
            stats["points"] += 1
            if label_str:
                msp.add_text(label_str, height=text_height, dxfattribs={"layer": "LABELS", "insert": (x + text_height * 0.4, y + text_height * 0.4)})
                stats["labels"] += 1
        elif gtype == "LineString":
            coords_2d = [(pt[0], pt[1]) for pt in coords]
            msp.add_lwpolyline(coords_2d, dxfattribs={"layer": layer_name})
            stats["polylines"] += 1
            if label_str:
                mx, my, angle = calculate_segment_midpoint_and_angle(coords_2d)
                msp.add_text(label_str, height=text_height, dxfattribs={"layer": "LABELS", "rotation": angle, "insert": (mx, my + text_height * 0.3)})
                stats["labels"] += 1
        elif gtype == "Polygon":
            coords_2d = [(pt[0], pt[1]) for pt in coords]
            msp.add_lwpolyline(coords_2d, close=True, dxfattribs={"layer": layer_name})
            stats["polygons"] += 1
            if label_str and "label_point" in feat and feat["label_point"]:
                lx, ly = feat["label_point"]
                txt = msp.add_text(label_str, height=text_height, dxfattribs={"layer": "LABELS"})
                txt.set_placement((lx, ly), align=TextEntityAlignment.MIDDLE_CENTER)
                stats["labels"] += 1

    doc.saveas(output_path)
    return stats
