from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"
SAMPLES = ROOT / "deliverables" / "samples"
TABLES = ROOT / "deliverables" / "tables"
PDFS = ROOT / "deliverables" / "sample_pdfs"
VERSION = "saig29-1.0"
TEMPLATE = "{material_code}_{safe_name}_{w}x{h}mm_bleed{b}mm_{material}.pdf"
TIERS = {
    "fine_print": dict(label="精印类", dpi_threshold=300, bleed_mm=3),
    "indoor_photo": dict(label="室内写真", dpi_threshold=150, bleed_mm=3),
    "large_format": dict(label="大幅喷绘", dpi_threshold=72, bleed_mm=5),
}
LIMITS = {"fine_print": (72, 600), "indoor_photo": (50, 300), "large_format": (30, 150)}
DEFAULTS = dict(version=1, strict_mode=True, default_bleed_mode="mirror", naming_template=TEMPLATE,
                slug_mm=14, max_pdf_side_mm=5080, scale_policy="auto_standard", bg_color="#FFFFFF", tiers=TIERS)
TABLE_INDEX = {"table_summit10": ("峰会标准10项", 10), "table_bagong_outdoor": ("巴公房子户外示例", 6)}
MAX_IMAGE_BYTES = 60 * 1024**2
MAX_TABLE_BYTES = 10 * 1024**2


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Problem(Exception):
    def __init__(self, code="E_BAD_REQUEST", message="请求参数无效", status=400, **details):
        super().__init__(message)
        self.code, self.message, self.status, self.details = code, message, status, details
