"""Minimal PDF 1.7 writer. All offsets and stream lengths are byte counts."""
import io
import zlib
from xml.sax.saxutils import escape

from PIL import Image

AUTHOR = "Jiang'an Hummingbird Creative (SAIG #29)"
CREATOR = "SAIG29 PrintPrep Local Engine"
PRODUCER = "SAIG29 PurePython PDF Writer 1.0"
PT = 72 / 25.4


def fmt(n):
    return f"{n:.7f}".rstrip("0").rstrip(".") or "0"


def nums(*values):
    return " ".join(map(fmt, values))


def stream(data, attributes=""):
    return (f"<< /Length {len(data)} {attributes} >>\nstream\n".encode("ascii")
            + data + b"\nendstream")


def image_object(image: Image.Image, lossless=False):
    if lossless:
        data, codec = zlib.compress(image.tobytes(), 5), "FlateDecode"
    else:
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=92, subsampling=2)
        data, codec = buf.getvalue(), "DCTDecode"
    return stream(data, f"/Type /XObject /Subtype /Image /Width {image.width} /Height {image.height}"
                        f" /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /{codec}")


def info(title):
    fields = dict(Title=title, Author=AUTHOR, Creator=CREATOR, Producer=PRODUCER)
    return ("<< " + " ".join(f"/{key} <FEFF{value.encode('utf-16be').hex().upper()}>"
                             for key, value in fields.items()) + " >>").encode("ascii")


def metadata(title, description):
    # Namespace identifiers are XML vocabulary only. There is no resource lookup.
    ns = "http:" + "//"
    xml = f"""<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="{ns}www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:dc="{ns}purl.org/dc/elements/1.1/"
 xmlns:xmp="{ns}ns.adobe.com/xap/1.0/" xmlns:pdf="{ns}ns.adobe.com/pdf/1.3/"
 xmp:CreatorTool="{CREATOR}" pdf:Producer="{PRODUCER}">
<dc:title><rdf:Alt><rdf:li xml:lang="x-default">{escape(title)}</rdf:li></rdf:Alt></dc:title>
<dc:creator><rdf:Seq><rdf:li>{AUTHOR}</rdf:li></rdf:Seq></dc:creator>
<dc:description><rdf:Alt><rdf:li xml:lang="x-default">{escape(description)}</rdf:li></rdf:Alt></dc:description>
</rdf:Description></rdf:RDF></x:xmpmeta>"""
    return stream(xml.encode(), "/Type /Metadata /Subtype /XML")


def line(x, y, u, v):
    return f"{nums(x,y)} m {nums(u,v)} l S"


def target(x, y):
    r = 1.2 * PT
    arm = 1.5 * PT
    k = r * .55228474983
    return [
        line(x-arm, y, x+arm, y), line(x, y-arm, x, y+arm),
        nums(x+r, y) + " m",
        nums(x+r, y+k, x+k, y+r, x, y+r) + " c",
        nums(x-k, y+r, x-r, y+k, x-r, y) + " c",
        nums(x-r, y-k, x-k, y-r, x, y-r) + " c",
        nums(x+k, y-r, x+r, y-k, x+r, y) + " c S",
    ]


def slug(boxes):
    _, _, width, height = boxes["media"]
    bx, by, ex, ey = boxes["bleed"]
    tx, ty, ux, uy = boxes["trim"]
    inset = 1.5 * PT
    ops = ["0.25 w", "0 G", nums(inset,inset,width-2*inset,height-2*inset)+" re S"]
    for x, edge_x, dx in [(tx,bx,-1), (ux,ex,1)]:
        for y, edge_y, dy in [(ty,by,-1), (uy,ey,1)]:
            ops.append(line(x, edge_y+dy*PT, x, edge_y+dy*6*PT))
            ops.append(line(edge_x+dx*PT, y, edge_x+dx*6*PT, y))
            ops.extend(target(edge_x+dx*7*PT, edge_y+dy*7*PT))
    chip = min(4*PT, (ex-bx)/7)
    for i, rgb in enumerate([(0,1,1), (1,0,1), (1,1,0), (0,0,0), (.5,.5,.5), (.85,.85,.85)]):
        ops.append(f"{nums(*rgb)} rg {nums(width/2+(i-3)*chip, 2.4*PT, chip, 2.2*PT)} re f")
    return ops


def place(name, x, y, w, h):
    return f"q {nums(w,0,0,h,x,y)} cm /{name} Do Q"


def content(boxes, text, plate):
    bx, by, ex, ey = boxes["bleed"]
    tx, _, ux, _ = boxes["trim"]
    # Reserve the vertical extensions of both cut lines, including stroke width.
    gap = min(1.5*PT, (ux-tx)*.05)
    width = ux-tx-2*gap
    pw = min(plate.width / 600 * 72, width)
    ops = [place("Artwork", bx, by, ex-bx, ey-by), *slug(boxes),
           place("Plate", (bx+ex-pw)/2, ey+2*PT, pw, 10*PT)]
    # Separate rows keep small badges legible without crossing registration marks.
    lines = [text]
    if width < len(text)*3.7:
        left, right = text.split(" | DPI ", 1)
        lines = [left, "DPI " + right]
    for i, row in enumerate(lines):
        pt = min(7.5, width / (len(row)*.64))
        y = (9.6-3.1*i if len(lines)>1 else 8) * PT
        ops.append(f"0 g BT /F1 {fmt(pt)} Tf {nums(tx+gap,y)} Td ({row}) Tj ET")
    return "\n".join(ops).encode("ascii")


def build(boxes, artwork, plate, text, title, description):
    page_boxes = " ".join(f"/{name.title()}Box [{nums(*coords)}]" for name, coords in boxes.items())
    page = (f"<< /Type /Page /Parent 2 0 R {page_boxes} /UserUnit 1"
            " /Resources << /Font << /F1 4 0 R >> /XObject << /Artwork 5 0 R /Plate 6 0 R >> >>"
            " /Contents 7 0 R >>")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /Metadata 8 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        page.encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        image_object(artwork),
        image_object(plate, lossless=True),
        stream(zlib.compress(content(boxes, text, plate)), "/Filter /FlateDecode"),
        metadata(title, description),
        info(title),
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    pos = out.tell()
    count = len(objects)+1
    out.write(f"xref\n0 {count}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write((f"trailer\n<< /Size {count} /Root 1 0 R /Info 9 0 R >>\n"
               f"startxref\n{pos}\n%%EOF\n").encode())
    return out.getvalue()
