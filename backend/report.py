from .excel_io import csv_bytes, workbook


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def build(job):
    rows = [["物料编号", "名称", "成品宽(mm)", "成品高(mm)", "出血(mm)", "档位", "材质", "后道工艺", "数量",
             "补出血模式", "比例", "阈值DPI", "有效DPI-X", "有效DPI-Y", "最低有效DPI", "最低像素", "原稿像素",
             "比例偏差(%)", "安全区(mm)", "预警", "质检", "出片状态", "错误码", "文件名", "回读通过", "最大误差(mm)",
             "原稿DPI-X", "原稿DPI-Y", "含出血图稿像素", "回读最低有效DPI"]]
    for m in job["items"]:
        q, v = m.get("qc") or {}, m.get("verify") or {}
        row = [m[k] for k in ("material_code", "name", "width_mm", "height_mm", "bleed_mm", "tier",
                               "material", "finish", "qty", "bleed_mode")]
        row += [m.get("scale", {}).get("label"), q.get("threshold_dpi"), q.get("effective_dpi_x"),
                q.get("effective_dpi_y"), q.get("min_dpi"), "×".join(map(str, q.get("required_px", []))),
                "×".join(map(str, q.get("actual_px", []))), q.get("aspect_deviation_pct"), q.get("safe_zone_mm"),
                ", ".join(m["warnings"] + q.get("flags", [])), q.get("status"), m["status"], m["error_code"],
                m["filename"], v.get("passed"), v.get("max_box_error_mm"),
                q.get("source_dpi_x"), q.get("source_dpi_y"), "×".join(map(str, q.get("placed_px", []))),
                v.get("min_dpi")]
        rows.append([safe_cell(value) for value in row])
    return {"xlsx": workbook({"印前质检明细": rows}), "csv": csv_bytes(rows)}
