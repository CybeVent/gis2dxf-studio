import math
import ezdxf
from ezdxf.enums import TextEntityAlignment

ezdxf.options.load_fonts = False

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

def build_dxf_from_features(features: list[dict], output_path: str, text_height: float = 2.5) -> dict:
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
            # Cycle distinct AutoCAD colors (1-6, skipping 2 which is reserved for LABELS)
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
                msp.add_text(
                    label_str,
                    height=text_height,
                    dxfattribs={
                        "layer": "LABELS",
                        "insert": (x + text_height * 0.4, y + text_height * 0.4),
                    },
                )
                stats["labels"] += 1

        elif gtype == "LineString":
            coords_2d = [(pt[0], pt[1]) for pt in coords]
            msp.add_lwpolyline(coords_2d, dxfattribs={"layer": layer_name})
            stats["polylines"] += 1

            if label_str:
                mx, my, angle = calculate_segment_midpoint_and_angle(coords_2d)
                msp.add_text(
                    label_str,
                    height=text_height,
                    dxfattribs={
                        "layer": "LABELS",
                        "rotation": angle,
                        "insert": (mx, my + text_height * 0.3),
                    },
                )
                stats["labels"] += 1

        elif gtype == "Polygon":
            coords_2d = [(pt[0], pt[1]) for pt in coords]
            msp.add_lwpolyline(coords_2d, close=True, dxfattribs={"layer": layer_name})
            stats["polygons"] += 1

            if label_str and "label_point" in feat and feat["label_point"]:
                lx, ly = feat["label_point"]
                txt = msp.add_text(
                    label_str,
                    height=text_height,
                    dxfattribs={"layer": "LABELS"},
                )
                txt.set_placement((lx, ly), align=TextEntityAlignment.MIDDLE_CENTER)
                stats["labels"] += 1

    doc.saveas(output_path)
    return stats
