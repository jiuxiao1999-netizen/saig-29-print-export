"""Generate and verify the ten PDFs from the public spreadsheet and original pixels."""
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.config import PDFS, SAMPLES, TABLES, TEMPLATE, TIERS, now
from backend.importer import parse_table
from backend.naming import filename, safe_pdf
from backend.pdf import engine, dpi
from backend.pdf.verify_pdf import verify


def main():
    start = time.monotonic()
    PDFS.mkdir(parents=True, exist_ok=True)
    table = TABLES / "峰会标准10项.xlsx"
    items = parse_table(table.name, table.read_bytes())[1]
    used = set()
    date = now()[:10]
    for i, item in enumerate(items, 1):
        art = SAMPLES / f"{item['material_code']}_{item['name']}.png"
        with Image.open(art) as im:
            qc = dpi.inspect(im.size, item, TIERS[item["tier"]]["dpi_threshold"])
        if qc["status"] != "PASS":
            raise ValueError(qc)
        den = engine.scale_den(item["width_mm"], item["height_mm"])
        item["qc"] = qc
        item["filename"] = filename(TEMPLATE, item, den, i, "HN29", used)
        path = safe_pdf(PDFS, item["filename"])
        raw = engine.export(art, item, qc, "mirror", "HN29", date)
        path.write_bytes(raw)
        checked = verify(path.read_bytes(), item, path.name)
        if not checked["passed"]:
            raise ValueError(checked)
        print(path.name, f"1:{den}", qc["min_dpi"], qc["status"], len(raw),
              checked["trim_error_mm"], checked["bleed_error_mm"], checked["slug_error_mm"], flush=True)
    elapsed = time.monotonic()-start
    print(f"{len(items)} verified in {elapsed:.2f}s")
    if len(items) != 10 or elapsed > 30:
        raise RuntimeError("样本数或运行耗时不达标")


if __name__ == "__main__":
    main()
