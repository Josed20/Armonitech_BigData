#!/usr/bin/env python3
"""
Local validation without third-party dependencies.

This script does not replace Databricks execution. It verifies the local
project artifacts that can be checked with the Python standard library:
notebook JSON integrity, static risk patterns, raw file inventory, GeoJSON,
shapefile headers, DBF record counts, GeoTIFF headers, and XLSX sheet sizes.
"""

from __future__ import annotations

import json
import math
import re
import struct
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
CODE_DIR = ROOT / "Codigo"
OUT_DIR = CODE_DIR / "00_Production" / "outputs"

NOTEBOOKS = [
    "01_Bronze/NB01_bronze_consolidation.ipynb",
    "01_Bronze/NB02_bronze_quality_checks.ipynb",
    "02_Silver/NB03_silver_dem_terrain.ipynb",
    "02_Silver/NB04_silver_sinpad_events.ipynb",
    "02_Silver/NB05_silver_climate_weather.ipynb",
    "02_Silver/NB06_silver_geospatial_vectors.ipynb",
    "03_Gold/NB07_gold_feature_engineering.ipynb",
    "03_Gold/NB08_gold_eda_features.ipynb",
    "04_Modelos/NB09_model_xgboost_susceptibility.ipynb",
    "04_Modelos/NB10_model_lstm_early_warning.ipynb",
    "04_Modelos/NB11_model_evaluation_comparison.ipynb",
]

STATIC_PATTERNS = {
    "databricks_runtime_required": [r"\bdbutils\b", r"\bspark\b", r"%pip"],
    "full_table_overwrite": [r"\.mode\(\s*[\"']overwrite[\"']\s*\)"],
    "pandas_driver_collect": [r"\.toPandas\(\)", r"\.collect\(\)"],
    "spatial_cross_join": [r"\.crossJoin\("],
    "python_udf": [r"@F\.udf", r"udf\("],
    "placeholder_or_fallback": [r"placeholder", r"if False", r"fallback"],
    "test_threshold_leakage": [
        r"precision_recall_curve\(\s*y_test",
        r"fbeta_score\(\s*y_test",
    ],
    "known_target_leakage_features": [
        r"num_eventos_historicos",
        r"recurrencia_anual",
        r"anios_con_evento",
    ],
}


def ensure_out_dir() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def notebook_summary(rel_path: str) -> dict:
    path = CODE_DIR / rel_path
    item: dict = {
        "path": str(path.relative_to(ROOT)),
        "exists": path.exists(),
        "json_ok": False,
        "cells": 0,
        "code_cells": 0,
        "markdown_cells": 0,
        "patterns": {},
        "headings": [],
        "local_execution_status": "not_checked",
    }

    if not path.exists():
        item["local_execution_status"] = "missing"
        return item

    try:
        nb = json.loads(read_text(path))
        item["json_ok"] = True
    except Exception as exc:
        item["error"] = str(exc)
        item["local_execution_status"] = "invalid_json"
        return item

    cells = nb.get("cells", [])
    item["cells"] = len(cells)
    item["code_cells"] = sum(c.get("cell_type") == "code" for c in cells)
    item["markdown_cells"] = sum(c.get("cell_type") == "markdown" for c in cells)

    source_all = []
    for cell in cells:
        source = "".join(cell.get("source", []))
        source_all.append(source)
        if cell.get("cell_type") == "markdown":
            for line in source.splitlines():
                if line.startswith("#"):
                    item["headings"].append(line.strip())
                    break

    joined = "\n".join(source_all)
    for name, patterns in STATIC_PATTERNS.items():
        matches = []
        for pattern in patterns:
            count = len(re.findall(pattern, joined, flags=re.IGNORECASE))
            if count:
                matches.append({"pattern": pattern, "count": count})
        item["patterns"][name] = matches

    if item["patterns"]["databricks_runtime_required"]:
        item["local_execution_status"] = "blocked_requires_databricks"
    else:
        item["local_execution_status"] = "standard_python_candidate"

    return item


def parse_tiff_value(fh, endian: str, field_type: int, count: int, raw_value: bytes):
    type_sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 11: 4, 12: 8}
    fmt_map = {
        1: "B",
        3: "H",
        4: "I",
        11: "f",
        12: "d",
    }
    size = type_sizes.get(field_type)
    if size is None:
        return None

    total_size = size * count
    if total_size <= 4:
        data = raw_value[:total_size]
    else:
        offset = struct.unpack(endian + "I", raw_value)[0]
        current = fh.tell()
        fh.seek(offset)
        data = fh.read(total_size)
        fh.seek(current)

    if field_type == 2:
        return data.rstrip(b"\x00").decode("utf-8", errors="replace")
    if field_type == 5:
        vals = []
        for idx in range(count):
            num, den = struct.unpack(endian + "II", data[idx * 8 : idx * 8 + 8])
            vals.append(num / den if den else None)
        return vals[0] if count == 1 else vals
    if field_type in fmt_map:
        fmt = endian + (fmt_map[field_type] * count)
        vals = struct.unpack(fmt, data)
        return vals[0] if count == 1 else list(vals)
    return None


def geotiff_info(path: Path) -> dict:
    info = {"path": str(path.relative_to(ROOT)), "exists": path.exists(), "ok": False}
    if not path.exists():
        return info
    try:
        with path.open("rb") as fh:
            byte_order = fh.read(2)
            if byte_order == b"II":
                endian = "<"
            elif byte_order == b"MM":
                endian = ">"
            else:
                raise ValueError("not a TIFF file")
            magic = struct.unpack(endian + "H", fh.read(2))[0]
            if magic != 42:
                raise ValueError(f"unsupported TIFF magic {magic}")
            ifd_offset = struct.unpack(endian + "I", fh.read(4))[0]
            fh.seek(ifd_offset)
            n_entries = struct.unpack(endian + "H", fh.read(2))[0]
            tags = {}
            for _ in range(n_entries):
                entry = fh.read(12)
                tag, field_type, count = struct.unpack(endian + "HHI", entry[:8])
                tags[tag] = parse_tiff_value(fh, endian, field_type, count, entry[8:12])

        width = tags.get(256)
        height = tags.get(257)
        pixel_scale = tags.get(33550)
        tiepoint = tags.get(33922)
        bbox = None
        approx_pixel_m = None
        if width and height and isinstance(pixel_scale, list) and isinstance(tiepoint, list):
            x0 = float(tiepoint[3])
            y0 = float(tiepoint[4])
            px = float(pixel_scale[0])
            py = float(pixel_scale[1])
            bbox = {
                "lon_min": x0,
                "lon_max": x0 + width * px,
                "lat_min": y0 - height * py,
                "lat_max": y0,
            }
            lat_mid = (bbox["lat_min"] + bbox["lat_max"]) / 2
            approx_pixel_m = {
                "x": px * 111320.0 * math.cos(math.radians(lat_mid)),
                "y": py * 111320.0,
            }

        info.update(
            {
                "ok": True,
                "width": width,
                "height": height,
                "compression": tags.get(259),
                "bits_per_sample": tags.get(258),
                "sample_format": tags.get(339),
                "pixel_scale": pixel_scale,
                "bbox": bbox,
                "approx_pixel_m": approx_pixel_m,
                "nodata": tags.get(42113),
            }
        )
    except Exception as exc:
        info["error"] = str(exc)
    return info


def dbf_record_count(path: Path) -> int | None:
    if not path.exists():
        return None
    with path.open("rb") as fh:
        header = fh.read(32)
    if len(header) < 12:
        return None
    return struct.unpack("<I", header[4:8])[0]


def shapefile_info(path: Path) -> dict:
    info = {"path": str(path.relative_to(ROOT)), "exists": path.exists(), "ok": False}
    if not path.exists():
        return info
    try:
        with path.open("rb") as fh:
            header = fh.read(100)
        if len(header) < 100:
            raise ValueError("header shorter than 100 bytes")
        file_code = struct.unpack(">i", header[0:4])[0]
        file_length_bytes = struct.unpack(">i", header[24:28])[0] * 2
        version = struct.unpack("<i", header[28:32])[0]
        shape_type = struct.unpack("<i", header[32:36])[0]
        xmin, ymin, xmax, ymax = struct.unpack("<dddd", header[36:68])
        dbf_path = path.with_suffix(".dbf")
        prj_path = path.with_suffix(".prj")
        info.update(
            {
                "ok": file_code == 9994,
                "file_code": file_code,
                "version": version,
                "shape_type": shape_type,
                "file_length_bytes": file_length_bytes,
                "bbox": {
                    "lon_min": xmin,
                    "lon_max": xmax,
                    "lat_min": ymin,
                    "lat_max": ymax,
                },
                "dbf_records": dbf_record_count(dbf_path),
                "has_dbf": dbf_path.exists(),
                "has_shx": path.with_suffix(".shx").exists(),
                "has_prj": prj_path.exists(),
                "prj_head": prj_path.read_text(errors="replace")[:120]
                if prj_path.exists()
                else None,
            }
        )
    except Exception as exc:
        info["error"] = str(exc)
    return info


def walk_coords(obj, coords):
    if isinstance(obj, (list, tuple)):
        if len(obj) >= 2 and all(isinstance(v, (int, float)) for v in obj[:2]):
            coords.append((float(obj[0]), float(obj[1])))
        else:
            for child in obj:
                walk_coords(child, coords)


def geojson_info(path: Path) -> dict:
    info = {"path": str(path.relative_to(ROOT)), "exists": path.exists(), "ok": False}
    if not path.exists():
        return info
    try:
        data = json.loads(read_text(path))
        features = data.get("features", [data] if data.get("type") == "Feature" else [])
        geom_types = Counter()
        coords = []
        waterway_types = Counter()
        for feature in features:
            geom = feature.get("geometry") or {}
            geom_types[geom.get("type", "UNKNOWN")] += 1
            walk_coords(geom.get("coordinates"), coords)
            props = feature.get("properties") or {}
            if props.get("waterway"):
                waterway_types[str(props.get("waterway"))] += 1
        bbox = None
        if coords:
            xs = [c[0] for c in coords]
            ys = [c[1] for c in coords]
            bbox = {
                "lon_min": min(xs),
                "lon_max": max(xs),
                "lat_min": min(ys),
                "lat_max": max(ys),
            }
        info.update(
            {
                "ok": True,
                "type": data.get("type"),
                "feature_count": len(features),
                "geometry_types": dict(geom_types),
                "waterway_types": dict(waterway_types),
                "coordinate_count": len(coords),
                "bbox": bbox,
            }
        )
    except Exception as exc:
        info["error"] = str(exc)
    return info


def xlsx_info(path: Path) -> dict:
    info = {"path": str(path.relative_to(ROOT)), "exists": path.exists(), "ok": False}
    if not path.exists():
        return info
    try:
        sheets = []
        with zipfile.ZipFile(path) as zf:
            worksheet_names = sorted(
                name
                for name in zf.namelist()
                if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
            )
            for name in worksheet_names:
                row_count = 0
                dimension = None
                with zf.open(name) as fh:
                    for event, elem in ET.iterparse(fh, events=("start", "end")):
                        tag = elem.tag.rsplit("}", 1)[-1]
                        if event == "start" and tag == "dimension":
                            dimension = elem.attrib.get("ref")
                        if event == "end" and tag == "row":
                            row_count += 1
                            elem.clear()
                sheets.append(
                    {"internal_name": name, "dimension": dimension, "rows": row_count}
                )
        info.update({"ok": True, "sheet_count": len(sheets), "sheets": sheets})
    except Exception as exc:
        info["error"] = str(exc)
    return info


def bbox_inside(inner: dict | None, outer: dict) -> bool | None:
    if not inner:
        return None
    return (
        inner["lon_min"] >= outer["lon_min"]
        and inner["lon_max"] <= outer["lon_max"]
        and inner["lat_min"] >= outer["lat_min"]
        and inner["lat_max"] <= outer["lat_max"]
    )


def collect_data_inventory() -> dict:
    bbox_lima_este = {
        "lon_min": -76.85,
        "lon_max": -76.55,
        "lat_min": -12.05,
        "lat_max": -11.75,
    }
    inventory: dict = {"bbox_lima_este_contract": bbox_lima_este}

    dem_paths = sorted((CODE_DIR / "DATA-JOSE").glob("*.tif"))
    inventory["dem"] = [geotiff_info(path) for path in dem_paths]
    for item in inventory["dem"]:
        item["inside_contract_bbox"] = bbox_inside(item.get("bbox"), bbox_lima_este)

    water_path = CODE_DIR / "DATA-JOSE" / "waterways_chosica.geojson"
    inventory["waterways"] = geojson_info(water_path)
    inventory["waterways"]["inside_contract_bbox"] = bbox_inside(
        inventory["waterways"].get("bbox"), bbox_lima_este
    )

    shp_paths = sorted((CODE_DIR / "DATA_LUCERO" / "sinpad_2010_2023").glob("*/*.shp"))
    shp_items = [shapefile_info(path) for path in shp_paths]
    inventory["sinpad_shapefiles"] = shp_items
    inventory["sinpad_summary"] = {
        "files": len(shp_items),
        "ok_files": sum(1 for item in shp_items if item.get("ok")),
        "dbf_records_total": sum(item.get("dbf_records") or 0 for item in shp_items),
        "years": sorted(
            {
                int(match.group(1))
                for item in shp_items
                for match in [re.search(r"(20\d{2})", Path(item["path"]).name)]
                if match
            }
        ),
        "shape_types": dict(Counter(item.get("shape_type") for item in shp_items)),
    }

    xlsx_path = CODE_DIR / "DATA_LUCERO" / "BD-EMER-Y-DAÑOS-INTEGRADA-2003-2020-validada.xlsx"
    inventory["indeci_xlsx"] = xlsx_info(xlsx_path)

    return inventory


def static_decisions(notebooks: list[dict], inventory: dict) -> list[dict]:
    decisions = []

    blockers = [
        nb["path"]
        for nb in notebooks
        if nb["local_execution_status"] == "blocked_requires_databricks"
    ]
    decisions.append(
        {
            "area": "execution",
            "status": "databricks_required",
            "decision": (
                "The 11 official notebooks must be executed in Databricks because "
                "they require spark, dbutils, Unity Catalog Volumes, and notebook "
                "scoped libraries."
            ),
            "evidence_count": len(blockers),
        }
    )

    leakage_sources = [
        nb["path"]
        for nb in notebooks
        if nb["patterns"].get("known_target_leakage_features")
    ]
    decisions.append(
        {
            "area": "ml_validation",
            "status": "requires_fix_before_final_metrics",
            "decision": (
                "Do not present metrics as final until leakage features derived "
                "from historical target counts are excluded from model training."
            ),
            "evidence": leakage_sources,
        }
    )

    cross_join_sources = [
        nb["path"] for nb in notebooks if nb["patterns"].get("spatial_cross_join")
    ]
    decisions.append(
        {
            "area": "spark_performance",
            "status": "optimize",
            "decision": (
                "Spatial joins should use Sedona spatial partitioning or H3/S2 "
                "candidate pruning before distance calculations."
            ),
            "evidence": cross_join_sources,
        }
    )

    dem_ok = all(item.get("ok") for item in inventory.get("dem", []))
    water_ok = inventory.get("waterways", {}).get("ok", False)
    sinpad_ok = inventory.get("sinpad_summary", {}).get("ok_files", 0) >= 10
    decisions.append(
        {
            "area": "raw_data",
            "status": "usable_for_pipeline" if dem_ok and water_ok and sinpad_ok else "review",
            "decision": (
                "Local raw DEM, waterways, and SINPAD files are structurally "
                "present. Semantic cleaning still has to be confirmed in Delta "
                "after Databricks execution."
            ),
            "evidence": {
                "dem_files": len(inventory.get("dem", [])),
                "waterway_features": inventory.get("waterways", {}).get("feature_count"),
                "sinpad_records_total": inventory.get("sinpad_summary", {}).get(
                    "dbf_records_total"
                ),
            },
        }
    )

    return decisions


def write_markdown(report: dict) -> None:
    lines = []
    lines.append("# Validation Report - Huaicos Pipeline")
    lines.append("")
    lines.append(f"Generated: {report['generated_at']}")
    lines.append("")
    lines.append("## Execution Status")
    lines.append("")
    lines.append(
        "Local execution of the Databricks notebooks is blocked in this machine "
        "because the runtime lacks spark, dbutils, pip, rasterio, and nbformat. "
        "The notebooks were parsed and statically validated; the production "
        "execution must be run in Databricks with the orchestrator provided."
    )
    lines.append("")
    lines.append("## Notebook Inventory")
    lines.append("")
    lines.append("| Notebook | JSON | Cells | Local status | Key risks |")
    lines.append("|---|---:|---:|---|---|")
    for nb in report["notebooks"]:
        risks = [
            name
            for name, matches in nb["patterns"].items()
            if matches and name != "databricks_runtime_required"
        ]
        lines.append(
            f"| `{nb['path']}` | {nb['json_ok']} | {nb['cells']} | "
            f"{nb['local_execution_status']} | {', '.join(risks) or 'none'} |"
        )
    lines.append("")
    lines.append("## Raw Data Summary")
    lines.append("")
    inv = report["data_inventory"]
    lines.append(f"- DEM files: {len(inv.get('dem', []))}")
    for dem in inv.get("dem", []):
        lines.append(
            f"  - `{dem['path']}`: ok={dem.get('ok')}, size="
            f"{dem.get('width')}x{dem.get('height')}, bbox={dem.get('bbox')}"
        )
    water = inv.get("waterways", {})
    lines.append(
        f"- Waterways GeoJSON: ok={water.get('ok')}, "
        f"features={water.get('feature_count')}, bbox={water.get('bbox')}"
    )
    sinpad = inv.get("sinpad_summary", {})
    lines.append(
        f"- SINPAD shapefiles: files={sinpad.get('files')}, "
        f"ok_files={sinpad.get('ok_files')}, "
        f"dbf_records_total={sinpad.get('dbf_records_total')}, "
        f"years={sinpad.get('years')}"
    )
    xlsx = inv.get("indeci_xlsx", {})
    lines.append(
        f"- INDECI XLSX: ok={xlsx.get('ok')}, sheets={xlsx.get('sheet_count')}"
    )
    for sheet in xlsx.get("sheets", []):
        lines.append(
            f"  - `{sheet['internal_name']}`: rows={sheet['rows']}, "
            f"dimension={sheet['dimension']}"
        )
    lines.append("")
    lines.append("## Decisions")
    lines.append("")
    for decision in report["decisions"]:
        lines.append(
            f"- **{decision['area']}** ({decision['status']}): "
            f"{decision['decision']}"
        )
    lines.append("")
    lines.append("## Presentation Position")
    lines.append("")
    lines.append(
        "Present the pipeline as architecturally complete and ready for Databricks "
        "execution, with explicit production controls added. Do not claim final "
        "model performance until the Databricks validation notebook confirms "
        "schema contracts, leakage-free features, temporal splits, and independent "
        "test metrics."
    )
    (OUT_DIR / "local_static_validation.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ensure_out_dir()
    notebooks = [notebook_summary(path) for path in NOTEBOOKS]
    inventory = collect_data_inventory()
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(ROOT),
        "notebooks": notebooks,
        "data_inventory": inventory,
        "decisions": static_decisions(notebooks, inventory),
    }
    (OUT_DIR / "local_static_validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    write_markdown(report)

    print("Local static validation completed.")
    print(f"JSON: {OUT_DIR / 'local_static_validation.json'}")
    print(f"MD:   {OUT_DIR / 'local_static_validation.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
