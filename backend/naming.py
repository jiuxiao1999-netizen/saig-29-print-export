import re
import unicodedata
from decimal import Decimal
from pathlib import Path

from .config import Problem

ALLOWED = {"material_code", "safe_name", "w", "h", "b", "material", "scale", "seq", "batch"}
BAD = re.compile(r'[/\\:*?"<>|]')


def sanitize_component(value):
    s = unicodedata.normalize("NFKC", str(value))
    s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("C"))
    s = BAD.sub("", s).replace("..", "").strip(" .")
    return re.sub(r"\s+", "-", s)[:60].rstrip(" .") or "unnamed"


def validate_template(template):
    if isinstance(template, str) and 0 < len(template) <= 180:
        fields = re.findall(r"\{(\w+)\}", template)
        rest = re.sub(r"\{\w+\}", "", template)
        if ("material_code" in fields and set(fields) <= ALLOWED and template.endswith(".pdf")
                and not BAD.search(rest) and not re.search(r"[{}\x00-\x1f]|\.\.", rest)
                and not template.startswith(".")):
            return
    raise Problem("E_TEMPLATE_INVALID", "命名须含 {material_code}、以 .pdf 结尾且仅使用允许的字段")


def number(n):
    """Plain millimetres without trailing decimal zeros or exponent notation."""
    return format(Decimal(str(n)).normalize(), "f")


def trim_label(item):
    return f"{number(item['width_mm'])}x{number(item['height_mm'])}mm"


def filename(template, item, den, seq, batch, used):
    validate_template(template)
    data = dict(material_code=item["material_code"], safe_name=item["name"],
                w=number(item["width_mm"]), h=number(item["height_mm"]), b=number(item["bleed_mm"]),
                material=item["material"], scale=f"1to{den}", seq=f"{seq:02}", batch=batch)
    base = template.format(**{k: sanitize_component(v) for k, v in data.items()})[:-4]
    base = base.encode()[:235].decode(errors="ignore").strip(" .")
    name = base + ".pdf"
    while name.casefold() in used:
        name = f"{base}_{seq:02}.pdf"
        seq += 1
    used.add(name.casefold())
    return name


def safe_pdf(directory: Path, name: str):
    target = directory / name
    if (not re.fullmatch(r"[^/\\\x00]+\.pdf", name) or ".." in name or target.is_symlink()
            or target.resolve().parent != directory.resolve()):
        raise Problem("E_PATH_TRAVERSAL", "文件名超出输出目录")
    return target
