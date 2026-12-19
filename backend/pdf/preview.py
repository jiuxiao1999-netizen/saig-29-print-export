"""Render the actual PDF at bounded resolution, then add optional inspection guides."""
import io
import math
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import Problem
from .verify_pdf import read_pdf, verify


def load_pdfium():
    try:
        import pypdfium2
        return pypdfium2
    except (ImportError, OSError):
        pass
    try:
        site = Path(os.environ.get("PRINTPREP_PDF_SITE", Path.home() /
                    ".local/opt/hackathon-tools/venvs/markitdown/lib/python3.12/site-packages"))
        if site.is_dir() and str(site) not in sys.path:
            sys.path.append(str(site))
        import pypdfium2
        return pypdfium2
    except (ImportError, OSError, RuntimeError):
        return None


def _fallback(boxes, streams, objects, scale):
    # Interpret this writer's restricted drawing vocabulary, directly from PDF bytes.
    _, _, width, height = boxes["media"]
    img = Image.new("RGB", (math.ceil(width*scale), math.ceil(height*scale)), "white")
    draw = ImageDraw.Draw(img)

    def pt(x, y):
        return round(x*scale), round((height-y)*scale)

    def rect(x, y, w, h):
        return *pt(x,y+h), *pt(x+w,y)

    ink = "black"
    for line in streams[7].decode("ascii").splitlines():
        tokens = line.split()
        if line.endswith("Do Q"):
            w, _, _, h, x, y = map(float, tokens[1:7])
            if "/Artwork" in line:
                original = Image.open(io.BytesIO(streams[5]))
                original.draft("RGB", (max(1,round(w*scale)),max(1,round(h*scale))))
            else:
                size = tuple(map(int, re.search(rb"/Width (\d+) /Height (\d+)", objects[6]).groups()))
                original = Image.frombytes("RGB", size, streams[6])
            l, t, r, b = rect(x,y,w,h)
            img.paste(original.resize((max(1,r-l),max(1,b-t)), Image.Resampling.LANCZOS), (l,t))
            original.close()
        elif " l S" in line:
            x,y,_,u,v,*_ = tokens
            draw.line([pt(float(x),float(y)),pt(float(u),float(v))], fill="black")
        elif line.endswith(" m"):
            x,y = map(float,tokens[:2])
            r = 1.2*72/25.4
            draw.ellipse(rect(x-2*r,y-r,2*r,2*r),outline="black")
        elif line.endswith("re S"):
            draw.rectangle(rect(*map(float,tokens[:4])), outline="black")
        elif line.endswith("re f"):
            ink = tuple(round(float(v)*255) for v in tokens[:3])
            draw.rectangle(rect(*map(float,tokens[4:8])), fill=ink)
        elif " Tj " in line:
            text = line.split("(",1)[1].split(")",1)[0]
            face = ImageFont.load_default(size=max(1, round(float(tokens[4])*scale)))
            draw.text(pt(float(tokens[6]),float(tokens[7])),text,fill="black",font=face,anchor="ls")
    return img


def _guides(image, boxes, item, overlay):
    _,_,w,h = boxes["media"]
    safe = item["qc"]["safe_zone_mm"]*72/25.4/item["scale"]["den"]
    if item["qc"]["safe_zone_ok"]:
        boxes["safe"] = [n+sign*safe for n,sign in zip(boxes["trim"], (1,1,-1,-1))]
    draw = ImageDraw.Draw(image)
    for name, color in (("media","#667085"), ("trim","#EB183D"), ("bleed","#1768F5"), ("safe","#09A754")):
        if name not in overlay or name not in boxes:
            continue
        x,y,u,v = boxes[name]
        l,r = [round(n/w*(image.width-1)) for n in (x,u)]
        t,b = [round((1-n/h)*(image.height-1)) for n in (v,y)]
        if name in ("media","trim"):
            draw.rectangle((l,t,r,b),outline=color,width=2)
        else:
            for j in (t,b):
                for i in range(l,r,14):
                    draw.line((i,j,min(r,i+8),j), fill=color, width=2)
            for i in (l,r):
                for j in range(t,b,14):
                    draw.line((i,j,i,min(j+8,b)), fill=color, width=2)


def render(raw, item, dpi, overlay, focus):
    layers = set(filter(None, overlay.split(",")))
    if not 1 <= dpi <= 600 or layers - {"trim","bleed","media","safe"}:
        raise Problem(message="无效的预览精度或叠线")
    if not verify(raw, item, item["filename"])["passed"]:
        raise Problem("E_PDF_VERIFY_FAILED", "成品回读失败，已停止预览", 500)
    boxes, streams, _, objects = read_pdf(raw)
    scale = min(dpi/72, 4096/max(boxes["media"]))
    pdfium = load_pdfium()
    if pdfium is not None:
        with pdfium.PdfDocument(raw) as doc:
            page = doc[0]
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil().convert("RGB")
            bitmap.close()
            page.close()
        source = "pypdfium2"
    else:
        image = _fallback(boxes, streams, objects, scale)
        source = "local-pdf-streams"
    _guides(image, boxes, item, layers)
    if focus:
        try:
            x,y,zoom = map(float, focus.split(","))
            if not (0 <= x <= 1 and 0 <= y <= 1 and 1 <= zoom <= 12):
                raise ValueError
        except ValueError:
            raise Problem(message="焦点格式为归一化 x,y 和 1 至 12 倍放大") from None
        w,h = image.size
        a,b = max(1,round(w/zoom)), max(1,round(h/zoom))
        l,t = min(w-a,max(0,round(x*w-a/2))), min(h-b,max(0,round(y*h-b/2)))
        image = image.crop((l,t,l+a,t+b)).resize((w,h),Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, "PNG", compress_level=3)
    return buf.getvalue(), image.size, source
