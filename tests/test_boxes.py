import io

import pypdfium2
import pytest
from pdfminer.high_level import extract_text

from backend.pdf import dpi, engine
from backend.pdf.verify_pdf import read_pdf


@pytest.mark.parametrize("w,h,b,den", [(210,297,3,1), (6000,3000,5,10), (90,130,0,1),
                                       (50801,4000,2.5,20), (102000,4000,3,50), (300000,60000,5,100)])
def test_roundtrip_all_four_boxes(space, tiny, w,h,b,den):
    item = dict(width_mm=w, height_mm=h, bleed_mm=b, material_code="T-01", name="台卡",
                material="相纸", finish="切边", color_mode="CMYK", tier="fine_print")
    src = space / "art.png"
    src.write_bytes(tiny)
    pdf = engine.export(src,item,dpi.inspect([300,300],item,300),"mirror","A1","2026-12-18")
    own = read_pdf(pdf)[0]
    with pypdfium2.PdfDocument(pdf) as doc:
        assert len(doc) == 1
        page = doc[0]
        other = {k:getattr(page, "get_"+k+"box")() for k in own}
        page.close()
    for boxes in [own,other]:
        assert set(boxes)=={"media","trim","bleed","crop"}
        assert list(boxes["crop"]) == list(boxes["media"])
        t,e,m = [boxes[k] for k in ("trim","bleed","media")]
        assert (t[2]-t[0])*25.4/72*den == pytest.approx(w,abs=.1)
        assert (t[3]-t[1])*25.4/72*den == pytest.approx(h,abs=.1)
        for j,sign in enumerate([1,1,-1,-1]):
            assert (t[j]-e[j])*25.4/72*den*sign == pytest.approx(b,abs=.1)
            assert (e[j]-m[j])*25.4/72*sign == pytest.approx(14,abs=.1)
    text=extract_text(io.BytesIO(pdf))
    assert f"SCALE 1:{den}" in text and f"TRIM {w}x{h}mm" in text
    if w == 6000:
        assert own["trim"][2]-own["trim"][0] == pytest.approx(1700.7874,abs=.0001)
