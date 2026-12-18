"""Small, bounded, read-only OOXML reader. No formulas or external relationships executed."""
import csv
import io
import posixpath
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import xlsxwriter


def csv_bytes(rows):
    buf = io.StringIO(newline="")
    csv.writer(buf).writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def workbook(sheets):
    buf = io.BytesIO()
    with xlsxwriter.Workbook(buf, {"in_memory": True, "strings_to_urls": False, "strings_to_formulas": False}) as book:
        book.set_properties({"author": "SAIG 29", "company": "Hummingbird Creative"})
        header = book.add_format({"bold": True, "bg_color": "#0B4F4A", "font_color": "#FFFFFF", "valign": "vcenter"})
        fail = book.add_format({"font_color": "#BC243C", "bg_color": "#FCE8E5", "bold": True})
        warn = book.add_format({"font_color": "#AE590E", "bg_color": "#FFF3D3", "bold": True})
        for title, rows in sheets.items():
            sheet = book.add_worksheet(title)
            sheet.freeze_panes(1, 1)
            sheet.set_row(0, 28)
            sheet.autofilter(0, 0, len(rows)-1, len(rows[0])-1)
            for j, col in enumerate(zip(*rows)):
                sheet.set_column(j, j, min(72, max(14, max(len(str(x).encode()) for x in col) * .8 + 4)))
            for i, row in enumerate(rows):
                sheet.write_row(i, 0, row, header if not i else fail if "FAIL" in row else warn if "WARN" in row else None)
    return buf.getvalue()


def _xml(archive, name):
    data = archive.read(name)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\0" in data:
        raise ValueError
    return ET.fromstring(data)


def _column(ref):
    val = 0
    for c in re.match("[A-Z]+", ref).group():
        val = val * 26 + ord(c) - 64
    if not 1 <= val <= 1024:
        raise ValueError
    return val - 1


def _strings(node):
    return "".join(x.text or "" for x in node.iterfind(".//{*}t"))


def read_xlsx(blob):
    with ZipFile(io.BytesIO(blob)) as archive:
        members = archive.infolist()
        if len(members) > 2000 or sum(m.file_size for m in members) > 48 * 1024**2:
            raise ValueError
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = [_strings(si) for si in _xml(archive, "xl/sharedStrings.xml")]
        rels = {}
        if "xl/_rels/workbook.xml.rels" in archive.namelist():
            for r in _xml(archive, "xl/_rels/workbook.xml.rels"):
                if r.get("TargetMode") != "External":
                    rels[r.get("Id")] = posixpath.normpath(posixpath.join("xl", r.get("Target"))).lstrip("/")
        result = {}
        for idx, sheet in enumerate(_xml(archive, "xl/workbook.xml").iterfind(".//{*}sheet"), 1):
            rid = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), "")
            target = rels.get(rid, f"xl/worksheets/sheet{idx}.xml")
            if not target.startswith("xl/worksheets/"):
                continue
            rows = []
            for row in _xml(archive, target).iterfind(".//{*}sheetData/{*}row"):
                values = []
                for c in row.findall("{*}c"):
                    col = _column(c.get("r")) if c.get("r") else len(values)
                    typ = c.get("t")
                    val = c.findtext("{*}v", "")
                    if typ == "s":
                        val = shared[int(val)]
                    elif typ == "inlineStr":
                        val = _strings(c)
                    elif typ == "e":
                        val = ""
                    values.extend([""] * (col + 1 - len(values)))
                    values[col] = val
                if any(values):
                    rows.append(values)
                if len(rows) > 10000:
                    raise ValueError
            result[sheet.get("name")] = rows
        return result


def read_csv(blob):
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return list(csv.reader(io.StringIO(blob.decode(encoding))))
        except UnicodeDecodeError:
            continue
    raise ValueError
