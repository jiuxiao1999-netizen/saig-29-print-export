from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import Problem
from ..naming import number, sanitize_component, trim_label

FONTS = (
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)


@lru_cache(maxsize=32)
def font(size, light=False):
    paths = (FONTS[1], FONTS[0], *FONTS[2:]) if light else FONTS
    for path in paths:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=max(1, size))
            except OSError:
                continue
    raise Problem("E_FONT_MISSING", "未找到可用中文字体", 500)


@lru_cache(maxsize=4096)
def supported(path, char):
    face = ImageFont.truetype(path, 36)
    mask = bytes(face.getmask(char))
    return bool(mask and any(mask) and mask != bytes(face.getmask(chr(0x10ffff))))


def check_text(face, text):
    if any(not supported(face.path, c) for c in set(text) if not c.isspace()):
        raise Problem("E_FONT_MISSING", "字体缺少所需字形，请检查物料字段", 500)


def ready():
    if not any(Path(path).is_file() for path in FONTS):
        return False
    try:
        for light in (False, True):
            check_text(font(40, light), "蜂鸟创意印前成品裁切出血")
        return True
    except Problem:
        return False


def plate(item, qc, den, batch, date, available_mm):
    # Two physical rows, rendered at 4x the final 600 dpi sampling rate.
    code, name, material, finish, color = [sanitize_component(item[k]) for k in
                                          ("material_code", "name", "material", "finish", "color_mode")]
    line1 = (f"{code}  |  {name}  |  比例 1:{den} · 成品 {trim_label(item)}"
             f"  |  出血 {number(item['bleed_mm'])}mm  |  {material}")
    line2 = (f"{finish}  |  DPI {qc['effective_dpi_x']:.2f}/{qc['effective_dpi_y']:.2f} {qc['status']}"
             f"  |  {color}  |  {batch}  {date}")
    ppm = 600 / 25.4
    width, height = round(min(260, max(70, available_mm)) * ppm), round(10 * ppm)
    im = Image.new("RGB", (width*4, height*4), "white")
    draw = ImageDraw.Draw(im)
    ink = {"PASS": "#0B4F4A", "WARN": "#A85000", "FAIL": "#BC243C"}[qc["status"]]
    draw.rectangle((0, 48, 45, im.height-48), fill=ink)
    for i, text in enumerate((line1, line2)):
        face = font(260, bool(i))
        size = min(260, int((im.width-160) * 260 / face.getlength(text)))
        face = font(max(1, size), bool(i))
        check_text(face, text)
        draw.text((100, round(im.height * (.29 + i*.42))), text, fill=ink if i else "#102C2A", font=face, anchor="lm")
    return im.resize((width, height), Image.Resampling.LANCZOS)
