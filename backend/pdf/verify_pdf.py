"""Independent reader for the local writer's classic xref, streams, boxes and metadata."""
import hashlib
import io
import math
import re
import xml.etree.ElementTree as ET
import zlib

from PIL import Image

from ..naming import number, sanitize_component, trim_label
from .engine import ascii_code

FORBIDDEN = tuple(b"/" + word + b"/" for word in (b"users", b"private", b"home", b"mac")) + (b"file:" + b"//", b"%2f" + b"users")


def clean(data):
    value = data.lower()
    return not any(fragment in value for fragment in FORBIDDEN)


def read_pdf(raw):
    if not raw.startswith(b"%PDF-1.7") or not raw.endswith(b"%%EOF\n"):
        raise ValueError
    xref = int(raw.rsplit(b"startxref\n", 1)[1].splitlines()[0])
    entries = raw[xref:].splitlines()
    if entries[:2] != [b"xref", b"0 10"]:
        raise ValueError
    offsets = [int(line[:10]) for line in entries[3:12]] + [xref]
    obj, streams = {}, {}
    for i in range(1, 10):
        data = raw[offsets[i-1]:offsets[i]]
        if not data.startswith(f"{i} 0 obj\n".encode()) or not data.endswith(b"\nendobj\n"):
            raise ValueError
        head, sep, tail = data.partition(b"\nstream\n")
        obj[i] = head
        if sep:
            n = int(re.search(rb"/Length (\d+)", head)[1])
            if tail[n:] != b"\nendstream\nendobj\n":
                raise ValueError
            streams[i] = zlib.decompress(tail[:n]) if b"/FlateDecode" in head else tail[:n]
    boxes = {k.decode().lower(): list(map(float, coords.split())) for k, coords in
             re.findall(rb"/(Trim|Media|Bleed|Crop)Box \[([^]]+)\]", obj[3])}
    info = {k.decode(): bytes.fromhex(v.decode()).decode("utf-16-be") for k, v in
            re.findall(rb"/(\w+) <FEFF([0-9A-F]+)>", obj[9])}
    ET.fromstring(streams[8])
    return boxes, streams, info, obj


def _placement(content, name):
    # The local writer emits one isolated, axis-aligned drawing per XObject.
    lines = [line for line in content.splitlines() if f"/{name} Do" in line]
    if len(lines) != 1:
        raise ValueError
    tokens = lines[0].split()
    if tokens[0] != "q" or tokens[7:] != ["cm", "/"+name, "Do", "Q"]:
        raise ValueError
    width, skew_x, skew_y, height, x, y = map(float, tokens[1:7])
    if skew_x or skew_y or not (width > 0 and height > 0):
        raise ValueError
    return [x, y, x+width, y+height], (width, height)


def _read_dpi(obj, streams, drawn_pt, scale, item, text):
    # Do not reuse the preflight crop or DPI functions. Resolve the page resource
    # and cross-check the declared pixel size against the actual JPEG header.
    ref = int(re.search(rb"/Artwork (\d+) 0 R\b", obj[3])[1])
    if ref != 5 or b"/Subtype /Image " not in obj[ref]:
        raise ValueError
    px = [int(re.search(key + rb" (\d+)\b", obj[ref])[1]) for key in (b"/Width", b"/Height")]
    with Image.open(io.BytesIO(streams[ref]), formats=["JPEG"]) as image:
        if list(image.size) != px:
            raise ValueError
    qc = item["qc"]
    w, h, b = item["width_mm"], item["height_mm"], item["bleed_mm"]
    dx, dy = (pixels * 25.4 / (pt*scale) for pixels, pt in zip(px, drawn_pt))
    minimum = min(dx, dy)
    threshold = qc["threshold_dpi"]
    pw, ph = qc["actual_px"]
    mismatch = abs(pw*h/(ph*w)-1)*100 > 2 + 1e-10
    # Only break a tie at a grade boundary with the physical size. The writer
    # serializes cm to 7 decimals, so an exact threshold can read just below it.
    def below(limit):
        for pixels, pt, nominal in zip(px, drawn_pt, (w+2*b, h+2*b)):
            boundary = pixels * 25.4 / limit
            length = pt*scale
            if abs(length-boundary) <= 5.01e-8*scale and abs(length-nominal) <= 5.01e-8*scale:
                length = nominal
            if pixels * 25.4 / length + 1e-10 < limit:
                return True
        return False

    if below(threshold*.75):
        status = "FAIL"
    elif below(threshold) or mismatch:
        status = "WARN"
    else:
        status = "PASS"
    values = dict(effective_dpi_x=round(dx, 4), effective_dpi_y=round(dy, 4),
                  min_dpi=round(minimum, 4), effective_dpi=round(minimum, 4))
    labels = re.findall(r"\bDPI ([\d.]+) (PASS|WARN|FAIL)\b", text)
    ok = (px == qc["placed_px"] and status == qc["status"]
          and labels == [(f"{qc['min_dpi']:.2f}", status)]
          and all(math.isclose(qc[k], v, abs_tol=.000101) for k,v in values.items()))
    return dict(dpi_ok=ok, placed_px=px, dpi_status=status, **values)


def verify(raw, item, actual_name):
    result = dict(material_code=item["material_code"], passed=False, max_box_error_mm=None,
                  metadata_clean=False, text_hits=[], naming_ok=False, dpi_ok=False)
    try:
        boxes, streams, info, obj = read_pdf(raw)
        w, h, b = item["width_mm"], item["height_mm"], item["bleed_mm"]
        d = next(s for s in (1,10,20,50,100) if max(w,h) / s <= 5080)
        scale = 25.4 / 72 * d
        trim, bleed, media = [boxes[k] for k in ("trim","bleed","media")]
        size_err = max(abs((trim[i+2]-trim[i])*scale-n) for i,n in enumerate((w,h)))
        bleed_err = max(abs((t-e)*scale*sign-b) for t,e,sign in zip(trim,bleed,(1,1,-1,-1)))
        slug_err = max(abs((e-m)*25.4/72*sign-14) for e,m,sign in zip(bleed,media,(1,1,-1,-1)))
        error = max(size_err, bleed_err, slug_err)
        content = streams[7].decode("ascii")
        art, drawn_pt = _placement(content, "Artwork")
        plate, _ = _placement(content, "Plate")
        placed = (max(abs(x-y) for x,y in zip(art, bleed))*scale <= .1
                  and trim[0] < plate[0] < plate[2] < trim[2] and bleed[3] < plate[1] < plate[3] < media[3])
        text = " ".join(re.findall(r"\(([^()]*)\) Tj", content))
        result.update(_read_dpi(obj, streams, drawn_pt, scale, item, text))
        expected = [f"CODE {ascii_code(item['material_code'])}", f"TRIM {trim_label(item)}", f"BLEED {number(b)}mm",
                    f"SCALE 1:{d}", f"DPI {item['qc']['min_dpi']:.2f} {result['dpi_status']}", "JOB ", "DATE "]
        hits = [key for key in expected if key in text]
        title = f"{sanitize_component(item['material_code'])} {sanitize_component(item['name'])} {trim_label(item)}"
        meta = (clean(raw) and all(clean(v) for v in streams.values()) and clean(str(info).encode())
                and info == dict(Title=title, Author="Jiang'an Hummingbird Creative (SAIG #29)",
                                 Creator="SAIG29 PrintPrep Local Engine", Producer="SAIG29 PurePython PDF Writer 1.0")
                and title in "".join(ET.fromstring(streams[8]).itertext()))
        naming = bool(actual_name == item["filename"] and re.fullmatch(r'[^/\\:*?"<>|\x00]+\.pdf', actual_name)
                      and ".." not in actual_name)
        digest = hashlib.sha256(raw).hexdigest()
        ok = (error <= .1 and result["dpi_ok"] and boxes["crop"] == media and media[:2] == [0,0] and b"/UserUnit 1 " in obj[3]
              and hits == expected and meta and naming and placed and digest == item.get("sha256",digest)
              and streams[5].startswith(b"\xff\xd8") and streams[6] and "0.25 w" in content
              and content.count(" l S") >= 16 and content.count(" re f") == 6 and "/Plate Do" in content)
        result.update(passed=bool(ok), max_box_error_mm=round(error, 8), trim_error_mm=round(size_err, 8),
                      bleed_error_mm=round(bleed_err, 8), slug_error_mm=round(slug_err, 8),
                      text_hits=hits, metadata_clean=meta, naming_ok=naming, placement_ok=placed)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError, ZeroDivisionError,
            Image.DecompressionBombError, zlib.error, ET.ParseError, StopIteration):
        pass
    return result
