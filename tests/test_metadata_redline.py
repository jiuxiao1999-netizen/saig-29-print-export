import io
import re
from zipfile import ZipFile

import pytest
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfparser import PDFParser
from pdfminer.utils import decode_text

from backend.config import FRONT, PDFS, ROOT, SAMPLES, TABLES
from backend.pdf.verify_pdf import read_pdf


def assert_clean(data):
    for slug in (b"Users",b"home",b"private",b"mac"):
        assert b"/"+slug.lower()+b"/" not in data.lower()
    assert b"file:"+b"//" not in data.lower()
    assert b"%2f"+b"users" not in data.lower()


@pytest.mark.parametrize("idx",range(10))
def test_all_raw_and_decoded_streams(idx,specimens):
    item=specimens[idx]
    raw=(PDFS/item["filename"]).read_bytes()
    _,streams,info,_=read_pdf(raw)
    assert_clean(raw)
    for data in streams.values():
        assert_clean(data)
    doc=PDFDocument(PDFParser(io.BytesIO(raw)))
    decoded={k:decode_text(v) for k,v in doc.info[0].items()}
    assert decoded==info
    assert info["Title"]==f"{item['material_code']} {item['name']} {item['width_mm']:g}x{item['height_mm']:g}mm"
    assert info["Author"]=="Jiang'an Hummingbird Creative (SAIG #29)"
    assert info["Producer"]=="SAIG29 PurePython PDF Writer 1.0"
    assert info["Creator"]=="SAIG29 PrintPrep Local Engine"
    assert_clean(str(info).encode())
    assert doc.catalog["Metadata"].resolve().get_data()==streams[8]
    assert info["Title"] in streams[8].decode()


def test_scoped_public_files_clean():
    files=[ROOT/".gitignore",*(ROOT/"backend").rglob("*.py"),*(ROOT/"tests").glob("*.py")]
    files += [ROOT/"scripts"/n for n in ("run.sh","setup_offline.sh","generate_samples.py",
                                         "generate_tables.py","build_sample_pdfs.py")]
    files += [*TABLES.iterdir(), *SAMPLES.iterdir()]
    for path in files:
        assert_clean(path.read_bytes())
        if path.suffix==".xlsx":
            with ZipFile(path) as z:
                for part in z.namelist():
                    assert_clean(z.read(part))


def test_offline_sources():
    for path in (ROOT/"backend").rglob("*.py"):
        source=path.read_text()
        assert not re.search(r"\b(?:requests|httpx)\.|https?://(?!127\.0\.0\.1:8729)",source)
    for path in FRONT.rglob("*"):
        if path.suffix in (".js",".css",".html"):
            assert not re.search(r"""(?:src\s*=|href\s*=|url\(|@import|fetch\()\s*["']?(?:https?:)?//(?!127\.0\.0\.1:8729)""",
                                 path.read_text(),re.I)
