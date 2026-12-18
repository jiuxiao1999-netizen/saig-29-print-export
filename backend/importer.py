import json
import math
import re
import unicodedata
from decimal import Decimal
from pathlib import Path

from .config import TIERS, Problem, MAX_TABLE_BYTES
from .excel_io import read_csv, read_xlsx
from .naming import sanitize_component

ALIASES = {
    "material_code": "物料编号 编号 代码 编码 code material_code",
    "name": "名称 物料名称 品名 name",
    "size": "规格 尺寸 宽×高 size",
    "width": "成品宽 宽度 宽 width width_mm 规格长",
    "height": "成品高 高度 高 height height_mm 规格宽 规格高",
    "material": "材质 material",
    "finish": "工艺 后道 后道工艺 finish",
    "tier": "档位 tier",
    "bleed": "出血 bleed bleed_mm",
    "qty": "数量 qty",
    "color_mode": "色彩 色彩模式 color_mode",
    "spec": "单件规格", "unit": "单位 unit", "notes": "点位名称 备注 notes", "depth": "深",
}
KEYS = {key: field for field, keys in ALIASES.items() for key in keys.split()}
PROFILE = {"#26": "26_material_list", "#27": "27_quote_rows", "generic": "generic"}


def clean(value):
    if value is None:
        return ""
    return unicodedata.normalize("NFKC", str(value)).strip()[:300]


def norm(key):
    return re.sub(r"\s+", "", clean(key)).lower().replace("x", "×").replace("*", "×")


def field(key):
    if key.startswith("宽×深×高"):
        return "triple"
    return KEYS.get(re.sub(r"\(mm?\)$", "", key))


def infer_tier(name, material, explicit="", warnings=None):
    for key, value in TIERS.items():
        if explicit in (key, value["label"]):
            return key
    for pattern, key in [(r"喷绘|桁架|背景板|刀旗|户外", "large_format"),
                         (r"写真|相纸|背胶|易拉宝|X展架|吊旗|PP", "indoor_photo"),
                         (r"铜版|PVC|工作证|桌卡|雪弗|KT|亚克力|UV|名片", "fine_print")]:
        if re.search(pattern, name + material, re.I):
            return key
    if warnings is not None:
        warnings.append("TIER_INFERRED")
    return "indoor_photo"


def _profile(title, headers, hint):
    if hint != "auto":
        return PROFILE[hint]
    if (title == "物料清单" or any(field(k) == "triple" for k in headers)
            or {"宽(m)", "深(m)"} <= set(headers)):
        return PROFILE["#26"]
    if {"物料名称", "规格长(m)", "规格宽(m)"} <= set(headers):
        return PROFILE["#27"]
    return "generic"


def _select(sheets, hint):
    options = []
    for title, rows in sheets.items():
        for idx, row in enumerate(rows[:30]):
            keys = [norm(k) for k in row]
            fields = {field(k) for k in keys}
            if not fields.intersection({"name", "material_code"}) or not fields.intersection(
                    {"width", "height", "size", "triple", "spec"}):
                continue
            profile = _profile(title, keys, "auto")
            if hint in ("#26", "#27") and profile == PROFILE[hint]:
                return profile, [dict(zip(keys, data)) for data in rows[idx+1:]]
            rank = 0 if title == "物料清单" else 1 if profile == PROFILE["#26"] else 2 if title == "活动报价单" else 3 if profile == PROFILE["#27"] else 4
            options.append((rank, _profile(title, keys, hint), keys, rows[idx+1:]))
            break
    if not options:
        raise ValueError
    _, profile, keys, rows = min(options, key=lambda x: x[0])
    return profile, [dict(zip(keys, row)) for row in rows]


def _numeric(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and 0 <= n <= 1e7 else 0
    except (TypeError, ValueError):
        return 0


def _mm(value, header="", unit="", force_m=False):
    m = re.fullmatch(r"(\d*\.?\d+)\s*(mm?|毫米|米)?", value.lower())
    if not m:
        return 0
    n = _numeric(m[1])
    if m[2] in ("mm", "毫米") or "(mm)" in header or header.endswith("_mm"):
        return n
    if m[2] in ("米", "m") or "(m)" in header:
        force_m = True
    elif unit:
        force_m = unit.lower() in ("m", "米")
    # Convert before entering binary floating point so 1.001 m stays 1001 mm.
    return float(Decimal(m[1]) * 1000) if force_m and n else n


def _dimensions(d, headers, profile):
    meters = profile != "generic"
    # Keep the legacy small, bare 宽/高 pair in metres. Never infer units per axis.
    if (not d.get("unit") and headers.get("width") == "宽" and headers.get("height") == "高"
            and all(re.fullmatch(r"\d\.\d+", d[k]) for k in ("width", "height"))):
        meters = True
    w = _mm(d.get("width", ""), headers.get("width", ""), d.get("unit"), meters)
    h = _mm(d.get("height", ""), headers.get("height", ""), d.get("unit"), meters)
    if not h and profile == PROFILE["#26"]:
        h = _mm(d.get("depth", ""), headers.get("depth", ""), d.get("unit"), True)
    for key in ("triple", "size", "spec"):
        raw = d.get(key, "").lower()
        if not raw:
            continue
        parts = re.split(r"[×x*]", raw)
        if key != "triple" and len(parts) < 2:
            continue
        as_m = meters or bool(re.search(r"(?<!m)m\s*$|(?<!毫)米\s*$", raw))
        units = raw.endswith(("mm", "毫米"))
        vals = [re.search(r"\d*\.?\d+\s*(?:mm?|毫米|米)?", p) for p in parts[:2]]
        sizes = [_mm(v[0].strip(), "(mm)" if units else headers.get(key, ""), d.get("unit"), as_m)
                 if v else 0 for v in vals]
        w = w or sizes[0]
        if len(sizes) > 1:
            h = h or sizes[1]
    return w, h


def parse_rows(rows, profile, tiers):
    items, seen = [], set()
    for row in rows:
        d, headers = {}, {}
        for k, value in row.items():
            key = norm(k)
            f = field(key)
            if f and (f not in d or not d[f]):
                d[f], headers[f] = clean(value), key
        code, name = d.get("material_code", ""), d.get("name", "")
        if not (code or name) or profile == PROFILE["#26"] and not code:
            continue
        if code in ("合计", "总计", "小计") or name in ("合计", "总计", "小计"):
            continue
        w, h = _dimensions(d, headers, profile)
        warnings = []
        if not w or not h:
            if profile == PROFILE["#27"]:
                w = h = 0
                warnings.append("SIZE_MISSING")
            else:
                warnings.extend(k for k, n in [("WIDTH_MISSING", w), ("HEIGHT_MISSING", h)] if not n)
        idx = len(items) + 1
        source_code = code or f"R{idx+1}"
        if profile == PROFILE["#27"] and not code.startswith("HN-"):
            code = f"Q27-{idx:02}"
        code = re.sub(r"[^\w.-]", "-", sanitize_component(code or f"M{idx:02}"))
        base, suffix = code, 2
        while code.casefold() in seen:
            code = f"{base[:55]}-{suffix}"
            suffix += 1
        if suffix > 2:
            warnings.append("DUPLICATE_CODE")
        seen.add(code.casefold())
        material = d.get("material") or "常规写真"
        tier = infer_tier(name, d.get("material", ""), d.get("tier"), warnings)
        bleed = d.get("bleed", "").lower().removesuffix("mm").removesuffix("毫米").strip()
        if bleed and (not re.fullmatch(r"\d*\.?\d+", bleed) or float(bleed) > 100):
            warnings.append("BLEED_INVALID")
            bleed = ""
        items.append(dict(material_code=code, source_code=source_code, name=name or code,
                          width_mm=w, height_mm=h, material=material, finish=d.get("finish") or "常规裁切",
                          tier=tier, bleed_mm=float(bleed) if bleed else float(tiers[tier]["bleed_mm"]),
                          bleed_default=not bleed, color_mode=d.get("color_mode") or "建议校对设备色",
                          qty=int(_numeric(d.get("qty"))) or 1, notes=d.get("notes", ""), unit=d.get("unit", ""),
                          warnings=warnings, design=dict(status="none", filename=None, original_px=None,
                                                        sha256=None, sample_key=None, uploaded_at=None)))
    if not items or len(items) > 1000:
        raise Problem("E_MATERIALS_EMPTY", "未识别到有效物料，或物料超过 1000 行", 422)
    return items


def parse_table(filename, blob, hint="auto", tiers=TIERS):
    fmt = Path(filename).suffix.lower()[1:]
    if len(blob) > MAX_TABLE_BYTES:
        raise Problem("E_FILE_TOO_LARGE", "尺寸表不可超过 10 MB", 413)
    if fmt not in ("xlsx", "csv", "json"):
        raise Problem("E_UNSUPPORTED_FILE", "请导入 XLSX、CSV 或 JSON 尺寸表", 415)
    if hint not in ("auto", *PROFILE):
        raise Problem()
    try:
        if fmt == "json":
            rows = json.loads(blob.decode("utf-8-sig"))
            if isinstance(rows, dict):
                rows = rows["items"]
            if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
                raise ValueError
            profile = _profile("", [norm(k) for k in rows[0]], hint)
        else:
            sheets = read_xlsx(blob) if fmt == "xlsx" else {"": read_csv(blob)}
            profile, rows = _select(sheets, hint)
        items = parse_rows(rows, profile, tiers)
    except Problem:
        raise
    except Exception:
        raise Problem("E_MATERIALS_EMPTY", "尺寸表无法解析，请检查文件、表头与尺寸列", 422) from None
    return profile, items
