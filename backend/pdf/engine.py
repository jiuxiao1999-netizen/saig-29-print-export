import re

from PIL import Image, ImageOps

from ..config import Problem
from ..naming import number, sanitize_component, trim_label
from . import bleed, fonts, writer

PT_PER_MM = 72.0 / 25.4
SLUG_PT = 14 * PT_PER_MM
SCALES = (1, 10, 20, 50, 100)


def scale_den(w, h):
    for d in SCALES:
        if min(w, h) > 0 and max(w, h) <= 5080 * d:
            return d
    raise Problem(message="成品宽高须大于零且不超过 508000 mm")


def layout(item):
    w, h, b = item["width_mm"], item["height_mm"], item["bleed_mm"]
    d = scale_den(w, h)
    margin = b+14*d
    media = [-margin, -margin, w+margin, h+margin]
    mm = dict(trim=[0,0,w,h], bleed=[-b,-b,w+b,h+b], media=media, crop=media)
    pt = {key: [(v+margin)*PT_PER_MM/d for v in coords] for key, coords in mm.items()}
    return dict(scale=dict(den=d, label=f"1:{d}", auto=True), boxes_mm=mm, boxes_pt=pt)


def ascii_code(code):
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", code)


def export(path, item, qc, mode, batch, date, bg_color="#FFFFFF"):
    geom = layout(item)
    den = geom["scale"]["den"]
    w, h, b = item["width_mm"], item["height_mm"], item["bleed_mm"]
    code = item["material_code"]
    label = fonts.plate(item, qc, den, batch, date, w/den-3)
    title = f"{sanitize_component(code)} {sanitize_component(item['name'])} {trim_label(item)}"
    desc = (f"{title} · 比例 1:{den} · 出血 {number(b)}mm · {sanitize_component(item['material'])}"
            f" · {sanitize_component(item['finish'])} · {qc['status']}")
    text = (f"CODE {ascii_code(code)} | TRIM {trim_label(item)} | BLEED {number(b)}mm | SCALE 1:{den}"
            f" | DPI {qc['min_dpi']:.2f} {qc['status']} | JOB {batch} | DATE {date}")
    with Image.open(path) as src:
        bleed.ensure_size(*src.size)
        ImageOps.exif_transpose(src, in_place=True)
        if list(src.size) != qc["actual_px"]:
            raise Problem("E_IMAGE_DECODE", "原稿像素与质检记录不一致", 422)
        artwork = bleed.prepare(src, w, h, b, mode, bg_color)
        if list(artwork.size) != qc["placed_px"] or mode != qc["bleed_mode"]:
            raise Problem("E_PDF_VERIFY_FAILED", "出血方式或图稿尺寸与预检不一致", 500)
        return writer.build(geom["boxes_pt"], artwork, label, text, title, desc)
