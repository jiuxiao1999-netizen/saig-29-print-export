import io
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend import storage as db
from backend.app import app
from backend.config import PDFS, ROOT, SAMPLES, TABLES, TIERS
from backend.importer import parse_table
from backend.pdf import dpi
from backend.pdf.preview import load_pdfium

load_pdfium()


@pytest.fixture
def space(monkeypatch):
    with tempfile.TemporaryDirectory(dir=ROOT/"var") as base:
        monkeypatch.setattr(db, "BASE", Path(base).resolve())
        db.init()
        yield db.BASE


@pytest.fixture
def client(space):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def summit(client):
    response = client.post("/api/datasets/import", json={"sample_table_key": "table_summit10"})
    assert response.status_code == 200
    return response.json()


@pytest.fixture
def tiny():
    buf = io.BytesIO()
    Image.new("RGB", (300,300), "#47A583").save(buf,"PNG")
    return buf.getvalue()


@pytest.fixture
def single(client, tiny):
    data = dict(name="席位卡", material_code="TEST-9", width_mm=25, height_mm=25, tier="fine_print")
    response = client.post("/api/designs/upload", data=data, files={"file":("原稿.png",tiny)})
    assert response.status_code == 200, response.text
    return response.json()["dataset_id"]


@pytest.fixture(scope="session")
def specimens():
    table = TABLES / "峰会标准10项.xlsx"
    items = parse_table(table.name, table.read_bytes())[1]
    for item in items:
        code = item["material_code"]
        path = next(PDFS.glob(code+"_*.pdf"))
        item["filename"] = path.name
        with Image.open(next(SAMPLES.glob(code+"_*.png"))) as im:
            item["qc"] = dpi.inspect(im.size, item, TIERS[item["tier"]]["dpi_threshold"])
    return items
