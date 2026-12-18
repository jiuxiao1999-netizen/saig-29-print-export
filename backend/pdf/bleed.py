from statistics import median_low

from PIL import Image, ImageOps

from ..config import Problem

# A 6 m backdrop genuinely needs 150 megapixels. Keep an explicit upper bound.
Image.MAX_IMAGE_PIXELS = 165_000_000


def ensure_size(w, h):
    if w*h > Image.MAX_IMAGE_PIXELS or max(w, h) > 65000:
        raise Problem("E_FILE_TOO_LARGE", "图像像素或出血后尺寸过大", 413)


def flatten(image, bg_color):
    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        layer = image.convert("RGBA")
        result = Image.new("RGB", layer.size, bg_color)
        result.paste(layer, mask=layer.getchannel("A"))
        return result
    return image if image.mode == "RGB" else image.convert("RGB")


def edge_color(image):
    w, h = image.size
    pixels = []
    for i in range(65):
        x, y = i*(w-1)//64, i*(h-1)//64
        pixels.extend(image.getpixel(p) for p in [(0,y),(w-1,y),(x,0),(x,h-1)])
    return tuple(median_low(channel) for channel in zip(*pixels))


def mirror(image, xpad, ypad):
    w, h = image.size
    if not xpad and not ypad:
        return image
    result = Image.new("RGB", (w+2*xpad, h+2*ypad))
    result.paste(image, (xpad, ypad))
    # Reflect horizontally first, then extend the complete rows including corners.
    for offset in range(0, xpad, w):
        n = min(xpad-offset, w)
        left = result.crop((xpad, ypad, xpad+n, ypad+h))
        right = result.crop((xpad+w-n, ypad, xpad+w, ypad+h))
        if offset//w % 2:
            left, right = right, left
        else:
            left, right = ImageOps.mirror(left), ImageOps.mirror(right)
        result.paste(left, (xpad-offset-n, ypad))
        result.paste(right, (xpad+w+offset, ypad))
    for offset in range(0, ypad, h):
        n = min(ypad-offset, h)
        top = result.crop((0, ypad, result.width, ypad+n))
        bottom = result.crop((0, ypad+h-n, result.width, ypad+h))
        if offset//h % 2:
            top, bottom = bottom, top
        else:
            top, bottom = ImageOps.flip(top), ImageOps.flip(bottom)
        result.paste(top, (0, ypad-offset-n))
        result.paste(bottom, (0, ypad+h+offset))
    return result


def placement(size, w, h, bleed, mode):
    """Return the exact output raster and per-edge padding used by prepare."""
    pw, ph = size
    if mode == "cover":
        ratio = min(pw/(w+2*bleed), ph/(h+2*bleed))
        return tuple(max(1, round(v*ratio)) for v in (w+2*bleed, h+2*bleed)), 0
    if mode not in ("contain", "mirror"):
        raise Problem()
    ratio = (max if mode == "contain" else min)(pw/w, ph/h)
    tw, th = max(1, round(w*ratio)), max(1, round(h*ratio))
    px = max(1, round(bleed*ratio)) if bleed else 0
    return (tw+2*px, th+2*px), px


def prepare(image, w, h, bleed, mode="mirror", bg_color="#FFFFFF"):
    size, px = placement(image.size, w, h, bleed, mode)
    ensure_size(*size)
    transparent = image.mode in ("RGBA", "LA") or "transparency" in image.info
    image = flatten(image, bg_color)
    if mode == "cover":
        return image if size == image.size else ImageOps.fit(image, size, method=Image.Resampling.LANCZOS)
    tw, th = size[0]-2*px, size[1]-2*px
    if mode == "contain":
        fill = "#F7F5F0" if transparent else edge_color(image)
        result = Image.new("RGB", size, fill)
        result.paste(image, (px+(tw-image.width)//2, px+(th-image.height)//2))
        return result
    if image.size != (tw, th):
        x, y = (image.width-tw)//2, (image.height-th)//2
        image = image.crop((x,y,x+tw,y+th))
    return mirror(image, px, px)
