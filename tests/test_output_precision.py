"""End-to-end checks against input measurements and the PDF's actual graphics."""
import io
import json
import re
from zipfile import ZipFile

import pypdfium2
import pytest
from pdfminer.high_level import extract_text
from pdfminer.pdfpage import PDFPage
from pdfminer.pdftypes import resolve1
from PIL import Image, ImageDraw

from backend.excel_io import csv_bytes, read_csv, read_xlsx, workbook
from backend.importer import parse_table
from backend.pdf import writer
from backend.pdf.verify_pdf import verify


def png(size):
    out = io.BytesIO()
    Image.new("RGB", size, "#225781").save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def plate_lines(monkeypatch):
    # Record the strings actually drawn on the Chinese bitmap plate.
    lines = []
    draw = ImageDraw.ImageDraw.text

    def record(self, xy, text, *args, **kwargs):
        lines.append(text)
        return draw(self, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    return lines


def bundle(client, job):
    item = job["items"][0]
    qc = item["qc"]
    path = "/api/jobs/" + job["job_id"]
    check = client.get(path + "/verify").json()
    assert check["all_passed"] and check["items"] == [item["verify"]]
    assert item["verify"]["dpi_ok"] and item["verify"]["dpi_status"] == qc["status"]
    assert item["verify"]["min_dpi"] == qc["min_dpi"]
    with ZipFile(io.BytesIO(client.get(path + "/bundle.zip").content)) as z:
        assert json.loads(z.read("manifest.json")) == job
        for rows in [read_csv(z.read("印前质检明细.csv")), read_xlsx(z.read("印前质检明细.xlsx"))["印前质检明细"]]:
            row = dict(zip(*rows))
            assert row["质检"] == qc["status"] and row["文件名"] == item["filename"]
            assert [float(row[k]) for k in ("成品宽(mm)", "成品高(mm)", "出血(mm)")] == [
                item["width_mm"], item["height_mm"], item["bleed_mm"]]
            assert [float(row[k]) for k in ("有效DPI-X", "有效DPI-Y", "最低有效DPI", "回读最低有效DPI")] == [
                qc["effective_dpi_x"], qc["effective_dpi_y"], qc["min_dpi"], qc["min_dpi"]]
        return z.read(item["filename"])


@pytest.mark.parametrize("ext", ["xlsx", "csv", "json"])
def test_fractional_mm_through_print(client, plate_lines, ext):
    rows = [["物料编号", "名称", "成品宽(mm)", "成品高(mm)", "出血(mm)", "档位"],
            ["FRAC", "异形卡片", 90.4, 130.4, 3.25, "fine_print"]]
    table = {"xlsx": workbook({"Sheet": rows}), "csv": csv_bytes(rows),
             "json": json.dumps([dict(code="FRAC", name="异形卡片", width_mm=90.4, height_mm=130.4,
                                      bleed_mm=3.25, tier="fine_print")]).encode()}[ext]
    ds = client.post("/api/datasets/import", files={"file": ("fraction."+ext, table)}).json()
    m = ds["items"][0]
    assert (m["width_mm"], m["height_mm"], m["bleed_mm"]) == (90.4, 130.4, 3.25)
    response = client.post("/api/datasets/"+ds["dataset_id"]+"/designs", data={"material_code": "FRAC"},
                           files={"file": ("card.png", png((1130, 1630)))})
    assert response.status_code == 200
    job = client.post("/api/jobs", json=dict(dataset_id=ds["dataset_id"], strict_mode=True)).json()
    item = job["items"][0]
    assert item["status"] == "exported" and "90.4x130.4mm_bleed3.25mm" in item["filename"]
    assert any("成品 90.4x130.4mm" in line and "出血 3.25mm" in line for line in plate_lines)
    pdf = bundle(client, job)
    assert "TRIM 90.4x130.4mm" in extract_text(io.BytesIO(pdf))
    with pypdfium2.PdfDocument(pdf) as doc:
        page = doc[0]
        for box, expected in [(page.get_trimbox(), (90.4,130.4)), (page.get_bleedbox(), (96.9,136.9)),
                              (page.get_mediabox(), (124.9,164.9)), (page.get_cropbox(), (124.9,164.9))]:
            assert [(box[i+2]-box[i])*25.4/72 for i in (0,1)] == pytest.approx(expected, abs=.01)
        page.close()
    wrong = verify(pdf, dict(item, width_mm=90, height_mm=130), item["filename"])
    assert not wrong["passed"] and wrong["trim_error_mm"] == pytest.approx(.4)


@pytest.mark.parametrize("row", [
    {"宽": 90.4, "高": 130.4}, {"规格": "90.4 × 130.4 mm"}, {"尺寸": "90.4x130.4"},
    {"宽": .0904, "高": .1304, "单位": "m"}, {"成品宽": 90.4, "成品高": 130.4, "单位": "毫米"},
])
def test_consistent_dimension_units(row):
    m = parse_table("units.json", json.dumps([dict(code="F", **row)]).encode())[1][0]
    assert (m["width_mm"], m["height_mm"]) == (90.4, 130.4)


@pytest.mark.parametrize("code,placed,minimum,mirror", [
    ("B-CARD", [1178, 900], 282.22, 304.80),
    ("HN-M10", [1085, 1537], 287.06, 306.11),
    ("HN-M09", [2530, 3549], 297.51, 305.97),
])
def test_cover_gate_and_actual_artwork(client, summit, plate_lines, code, placed, minimum, mirror):
    if code == "B-CARD":
        fields = dict(material_code=code, width_mm=100, height_mm=75, bleed_mm=3, tier="fine_print")
        ds = client.post("/api/designs/upload", data=fields, files={"file": ("B.png", png((1200,900)))}).json()
        body = dict(dataset_id=ds["dataset_id"])
    else:
        body = dict(dataset_id=summit["dataset_id"], use_builtin_samples=True, items=[dict(material_code=code)])
    normal = client.post("/api/jobs", json=body).json()["items"][0]
    assert normal["status"] == "exported" and normal["verify"]["dpi_status"] == "PASS"
    assert normal["qc"]["min_dpi"] == pytest.approx(mirror, abs=.01)
    body.update(bleed_mode="cover", strict_mode=True)
    qc = client.post("/api/qc/preview", json=body).json()["items"][0]["qc"]
    assert qc["status"] == "WARN" and qc["min_dpi"] == pytest.approx(minimum, abs=.01)
    assert qc["placed_px"] == placed and min(qc["source_dpi_x"], qc["source_dpi_y"]) >= 300
    blocked = client.post("/api/jobs", json=body).json()
    item = blocked["items"][0]
    assert item["qc"] == qc and item["error_code"] == "E_DPI_BLOCKED"
    assert item["status"] == "blocked" and not item["filename"]
    assert client.get("/api/jobs/"+blocked["job_id"]+"/items/"+code+"/pdf").status_code == 409
    body["strict_mode"] = False
    job = client.post("/api/jobs", json=body).json()
    item = job["items"][0]
    assert item["qc"] == qc and item["status"] == "exported_with_warning"
    label = f"DPI {qc['effective_dpi_x']:.2f}/{qc['effective_dpi_y']:.2f} WARN"
    assert any(label in line for line in plate_lines)
    pdf = bundle(client, job)
    assert f"DPI {minimum:.2f} WARN" in extract_text(io.BytesIO(pdf))
    page = next(PDFPage.get_pages(io.BytesIO(pdf)))
    art = resolve1(page.resources["XObject"]["Artwork"])
    assert [art["Width"], art["Height"]] == placed
    matrix = re.search(rb"q ([\d.]+) 0 0 ([\d.]+) [\d.]+ [\d.]+ cm /Artwork Do Q", page.contents[0].get_data())
    measured = min(art["Width"]*72/float(matrix[1]), art["Height"]*72/float(matrix[2]))
    assert measured == pytest.approx(qc["min_dpi"], abs=.0001)


def test_default_mode_override_and_wrong_grade(client, summit):
    assert client.put("/api/settings", json={"default_bleed_mode": "cover"}).status_code == 200
    pick = dict(material_code="HN-M10")
    body = dict(dataset_id=summit["dataset_id"], items=[pick], use_builtin_samples=True)
    assert client.post("/api/qc/preview", json=body).json()["items"][0]["qc"]["status"] == "WARN"
    pick["bleed_mode"] = "contain"
    item = client.post("/api/jobs", json=body).json()["items"][0]
    assert item["verify"]["dpi_ok"] and item["verify"]["dpi_status"] == "PASS"
    raw = client.get(item["urls"]["pdf"]).content
    # The digest, stored PASS and visible PASS still agree. Independent grading must fail.
    item["qc"]["threshold_dpi"] = 320
    check = verify(raw, item, item["filename"])
    assert not check["passed"] and not check["dpi_ok"] and check["dpi_status"] == "WARN"


def test_cover_fail_after_cropping(client, plate_lines):
    fields = dict(material_code="LOW", width_mm=100, height_mm=75, bleed_mm=3, tier="fine_print")
    ds = client.post("/api/designs/upload", data=fields, files={"file": ("low.png", png((900,675)))}).json()
    body = dict(dataset_id=ds["dataset_id"], bleed_mode="cover")
    item = client.post("/api/jobs", json=body).json()["items"][0]
    assert item["error_code"] == "E_DPI_BLOCKED" and item["qc"]["status"] == "FAIL"
    assert item["qc"]["source_dpi_y"] == 228.6
    job = client.post("/api/jobs", json=dict(body, strict_mode=False)).json()
    pdf = bundle(client, job)
    assert "DPI 211.59 FAIL" in extract_text(io.BytesIO(pdf))
    assert any(" FAIL" in line for line in plate_lines)


def test_verify_detects_matrix_drift_even_inside_box_tolerance(client, single, monkeypatch):
    place = writer.place

    def stretch(name, x, y, w, h):
        # A 0.05 mm change fits the box tolerance but makes the printed DPI wrong.
        if name == "Artwork":
            w += .05 * 72 / 25.4
        return place(name, x, y, w, h)

    monkeypatch.setattr(writer, "place", stretch)
    item = client.post("/api/jobs", json=dict(dataset_id=single)).json()["items"][0]
    assert item["error_code"] == "E_PDF_VERIFY_FAILED"
    assert item["verify"]["placement_ok"] and not item["verify"]["dpi_ok"]
    assert item["verify"]["min_dpi"] < item["qc"]["min_dpi"]


def test_verify_detects_incorrect_xobject_size(client, single, monkeypatch):
    image_object = writer.image_object

    def wrong_width(image, lossless=False):
        raw = image_object(image, lossless)
        return raw if lossless else raw.replace(b"/Width 372 ", b"/Width 371 ", 1)

    monkeypatch.setattr(writer, "image_object", wrong_width)
    item = client.post("/api/jobs", json=dict(dataset_id=single)).json()["items"][0]
    assert item["error_code"] == "E_PDF_VERIFY_FAILED" and not item["verify"]["dpi_ok"]
    assert not item["filename"]
