import io
import re

import pypdfium2
import pytest
from pdfminer.high_level import extract_text
from pdfminer.pdfpage import PDFPage
from pdfminer.pdftypes import resolve1
from PIL import Image

from backend.config import PDFS, SAMPLES, TABLES, TEMPLATE, TIERS
from backend.importer import parse_table
from backend.naming import filename
from backend.pdf.verify_pdf import verify


def test_inventory(specimens):
    assert len(specimens)==len(list(PDFS.glob("*.pdf")))==10
    assert len(list(SAMPLES.glob("HN-*.png")))==11
    assert (SAMPLES/"preview_contact_sheet.png").is_file()
    assert sum(p.stat().st_size for p in PDFS.glob("*.pdf"))<32*1024**2
    for title,n in [("峰会标准10项",10),("巴公房子户外示例",6)]:
        csv=TABLES/(title+".csv")
        xlsx=TABLES/(title+".xlsx")
        a=parse_table(csv.name,csv.read_bytes())[1]
        b=parse_table(xlsx.name,xlsx.read_bytes())[1]
        assert a==b and len(a)==n


@pytest.mark.parametrize("idx",range(10))
def test_pdfium_and_pdfminer_independently_read_every_file(specimens,idx):
    item=specimens[idx]
    den=10 if idx==0 else 1
    name=filename(TEMPLATE,item,den,idx+1,"HN29",set())
    path=PDFS/name
    assert name==item["filename"] and 0 < path.stat().st_size < 6*1024**2
    raw=path.read_bytes()
    assert raw.startswith(b"%PDF-1.7")
    w,h,b=item["width_mm"],item["height_mm"],item["bleed_mm"]
    check=verify(raw,item,name)
    assert check["passed"] and check["placement_ok"] and check["max_box_error_mm"]<=.1
    text=extract_text(io.BytesIO(raw))
    assert "CODE "+item["material_code"] in text
    assert f"SCALE 1:{den}" in text and f"TRIM {w:g}x{h:g}mm" in text
    assert "PASS" in text and "JOB HN29" in text
    with pypdfium2.PdfDocument(raw) as doc:
        assert len(doc)==1
        page=doc[0]
        t,e,m=page.get_trimbox(),page.get_bleedbox(),page.get_mediabox()
        assert page.get_cropbox()==m
        factor=25.4/72*den
        assert (t[2]-t[0])*factor==pytest.approx(w,abs=.1)
        assert (t[3]-t[1])*factor==pytest.approx(h,abs=.1)
        for k,sign in enumerate((1,1,-1,-1)):
            assert (t[k]-e[k])*factor*sign==pytest.approx(b,abs=.1)
            assert (e[k]-m[k])*25.4/72*sign==pytest.approx(14,abs=.1)
        bmp=page.render(scale=500/max(m))
        image=bmp.to_pil().convert("RGB")
        assert all(hi-lo>100 for lo,hi in image.getextrema())
        assert max(image.size) in (500,501)
        bmp.close()
        page.close()
    with Image.open(next(SAMPLES.glob(item["material_code"]+"_*.png"))) as art:
        actual=min(art.width/w,art.height/h)*25.4
        if idx==6:
            assert art.size==(7110,14220) and item["material"]=="5mm雪弗板室内写真UV"
    expected=["large_format"]*3+["indoor_photo"]*4+["fine_print"]*3
    assert item["tier"]==expected[idx]
    threshold=TIERS[item["tier"]]["dpi_threshold"]
    assert actual >= threshold*(1 if idx==6 else 1.02)
    qc=item["qc"]
    assert min(qc["source_dpi_x"],qc["source_dpi_y"])==pytest.approx(actual,abs=.0001)
    page=next(PDFPage.get_pages(io.BytesIO(raw)))
    art=resolve1(page.resources["XObject"]["Artwork"])
    op=re.search(rb"q ([\d.]+) 0 0 ([\d.]+) [\d.]+ [\d.]+ cm /Artwork Do Q",page.contents[0].get_data())
    measured=min(art["Width"]*72/float(op[1]),art["Height"]*72/float(op[2]))/den
    assert qc["min_dpi"]==pytest.approx(measured,abs=.0001) and qc["status"]=="PASS"
    assert check["dpi_ok"] and check["min_dpi"]==qc["min_dpi"] and check["dpi_status"]=="PASS"
