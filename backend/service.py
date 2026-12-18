"""Local datasets, synchronous QC jobs and immutable output snapshots."""
import hashlib
import io
import re
from pathlib import Path
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageOps

from . import privacy, report, storage as db
from .config import MAX_IMAGE_BYTES, SAMPLES, TABLE_INDEX, TABLES, VERSION, Problem, now
from .importer import parse_table
from .models import Selection
from .naming import filename, safe_pdf, sanitize_component
from .pdf import bleed, dpi, engine, fonts
from .pdf.verify_pdf import verify


def table_file(key):
    if key not in TABLE_INDEX:
        raise Problem("E_NOT_FOUND", "示例表不存在", 404)
    return TABLES / (TABLE_INDEX[key][0] + ".xlsx")


def sample_key(code):
    return "sample_" + code.lower().replace("-", "_")


def design_index():
    samples = {}
    for path in sorted(SAMPLES.glob("HN-*_*.png")):
        code, name = path.stem.split("_", 1)
        key = sample_key(code)
        with Image.open(path) as image:
            size = list(image.size)
        samples[key] = dict(sample_key=key, key=key, material_code=code, name=name, filename=path.name,
                            original_px=size, width_px=size[0], height_px=size[1],
                            file_url=f"/api/samples/designs/{key}/file")
    return samples


def sample_file(key):
    sample = design_index().get(key)
    if not sample:
        raise Problem("E_NOT_FOUND", "示例设计稿不存在", 404)
    return SAMPLES / sample["filename"]


def dataset(key):
    return db.read(db.record_path(key))


def job(key):
    return db.read(db.record_path(key, True))


def import_table(name, blob, hint="auto", builtin=False, persist=True):
    profile, items = parse_table(name, blob, hint, db.settings()["tiers"])
    name = Path(name.replace("\\", "/")).name
    result = dict(dataset_id=db.make_id("ds"), source_filename=sanitize_component(Path(name).stem)+Path(name).suffix,
                  source_format=Path(name).suffix[1:].lower(), compat_profile="builtin" if builtin else profile,
                  created_at=now(), item_count=len(items), items=items,
                  warnings=[f"{i['material_code']} · {w}" for i in items for w in i["warnings"]])
    if persist:
        db.save(db.folder("datasets") / (result["dataset_id"] + ".json"), result)
    return result


def find(data, code):
    for item in data["items"]:
        if item["material_code"] == code:
            return item
    raise Problem("E_ITEM_NOT_FOUND", "未找到此物料", 404)


def check_art(name, data, builtin=False):
    ext = Path(name).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise Problem("E_UNSUPPORTED_FILE", "请选择 PNG、JPEG 或 WebP 原稿", 415)
    if len(data) > MAX_IMAGE_BYTES:
        raise Problem("E_FILE_TOO_LARGE", "单张原稿不能超过 60 MB", 413)
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as im:
            bleed.ensure_size(*im.size)
            if not builtin:
                ImageOps.exif_transpose(im, in_place=True)
                im.load()
            size = list(im.size)
    except Problem:
        raise
    except Exception:
        raise Problem("E_IMAGE_DECODE", "设计稿无法解码，请检查图片是否完整", 422) from None
    return dict(status="builtin" if builtin else "uploaded",
                filename=sanitize_component(Path(name.replace("\\", "/")).stem)+ext,
                original_px=size, sha256=hashlib.sha256(data).hexdigest(), sample_key=None, uploaded_at=now())


def original(ds_id, code, ext):
    root = db.folder("uploads")
    directory = root / ds_id / code
    if (not re.fullmatch(r"ds_\d{8}_[0-9a-f]{12}", ds_id) or not re.fullmatch(r"[\w.-]+", code)
            or ".." in code or directory.resolve() != directory.absolute()
            or ext not in (".png", ".jpg", ".jpeg", ".webp")):
        raise Problem("E_PATH_TRAVERSAL", "非法原稿路径")
    path = directory / ("original" + ext)
    if path.is_symlink():
        raise Problem("E_PATH_TRAVERSAL", "非法原稿链接")
    return path


def assign(ds, codes, files, key=None):
    if key:
        path = sample_file(key)
        files = [(path.name, path.read_bytes())]
    if not codes or len(files) != len(codes) or len(set(codes)) != len(codes):
        raise Problem(message="请按相同顺序提交物料编号与原稿")
    pending = []
    for code, (name, data) in zip(codes, files):
        item = find(ds, code)
        art = check_art(name, data, bool(key))
        art["sample_key"] = key
        dest = original(ds["dataset_id"], code, Path(art["filename"]).suffix)
        pending.append((item, art, dest, data))
    for item, art, dest, data in pending:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = db.folder("tmp") / db.make_id("upload")
        tmp.write_bytes(data)
        tmp.replace(dest)
        old = item["design"]["filename"]
        if old and Path(old).suffix != dest.suffix:
            original(ds["dataset_id"], item["material_code"], Path(old).suffix).unlink(missing_ok=True)
        item["design"] = art
    db.save(db.folder("datasets") / (ds["dataset_id"]+".json"), ds)
    return ds


def _resolve(ds_id, item, pick, auto):
    key = pick.sample_key
    if not key and item["design"]["status"] != "none":
        art = item["design"]
        return original(ds_id, item["material_code"], Path(art["filename"]).suffix), art["original_px"]
    if not key and auto:
        key = sample_key(item["material_code"])
    if not key:
        raise Problem("E_IMAGE_DECODE", "请先为物料配置设计稿", 422)
    path = sample_file(key)
    with Image.open(path) as im:
        return path, list(im.size)


def _process(ds, job, cfg, req, pick, seq, used, directory):
    code = pick.material_code
    src = find(ds, code)
    m = {k:v for k,v in src.items() if k not in ("design", "notes", "source_code")}
    m.update(status="failed", error_code=None, filename=None, urls={}, qc=None,
             bleed_mode=pick.bleed_mode or job["bleed_mode"])
    rule = cfg["tiers"][m["tier"]]
    if m["bleed_default"]:
        m["bleed_mm"] = rule["bleed_mm"]
    try:
        m.update(engine.layout(m))
        path, size = _resolve(ds["dataset_id"], src, pick, req.use_builtin_samples)
        qc = m["qc"] = dpi.inspect(size, m, rule["dpi_threshold"], m["bleed_mode"])
        if directory is None:
            m["status"] = qc["status"]
            return m
        if (qc["status"] != "PASS" and job["strict_mode"]) or (
                qc["status"] == "FAIL" and (req.fail_hard or pick.allow_low_dpi is False)):
            m.update(status="blocked", error_code="E_DPI_BLOCKED", message="分辨率或长宽比未达标，已拦截出片")
            return m
        batch = job["job_id"]
        name = filename(cfg["naming_template"], m, m["scale"]["den"], seq, batch, used)
        dest = safe_pdf(directory, name)
        raw = engine.export(path, m, qc, m["bleed_mode"], batch, job["created_at"][:10],
                            pick.bg_color or req.bg_color or cfg["bg_color"])
        m.update(filename=name, sha256=hashlib.sha256(raw).hexdigest())
        m["verify"] = verify(raw, m, name)
        if not m["verify"]["passed"]:
            raise Problem("E_PDF_VERIFY_FAILED", "印前文件回读校验失败", 500)
        dest.write_bytes(raw)
        url = f"/api/jobs/{batch}/items/{quote(code,safe='')}/"
        m.update(status="exported" if qc["status"] == "PASS" else "exported_with_warning",
                 urls=dict(pdf=url+"pdf", preview_png=url+"preview.png"))
    except Problem as exc:
        m.update(error_code=exc.code, message=exc.message, filename=None)
    except (OSError, ValueError):
        m.update(error_code="E_IMAGE_DECODE", message="无法读取设计稿或写入成品文件", filename=None)
    return m


def process(req, dry=False):
    ds, cfg = dataset(req.dataset_id), db.settings()
    picks = req.items if req.items is not None else [Selection(material_code=i["material_code"]) for i in ds["items"]]
    if not picks or not dry and len(picks) > 20 or len({p.material_code for p in picks}) != len(picks):
        raise Problem(message="一次出片请选择 1 至 20 个不同物料")
    for pick in picks:
        find(ds, pick.material_code)
    if not dry and not fonts.ready():
        raise Problem("E_FONT_MISSING", "中文字体不可用", 500)
    result = dict(dataset_id=req.dataset_id, created_at=now(), engine_version=VERSION, settings=cfg,
                  strict_mode=cfg["strict_mode"] if req.strict_mode is None else req.strict_mode,
                  bleed_mode=req.bleed_mode or cfg["default_bleed_mode"])
    directory = None
    if not dry:
        result["job_id"] = db.make_id("job")
        directory = db.folder("exports") / result["job_id"]
        directory.mkdir()
    used = set()
    items = result["items"] = [_process(ds, result, cfg, req, pick, i, used, directory)
                               for i, pick in enumerate(picks, 1)]
    success = [i for i in items if i["filename"]]
    result["summary"] = dict(total=len(items), exported=len(success),
                             warn=sum(bool(i["qc"]) and i["qc"]["status"] != "PASS" for i in items),
                             blocked=sum(i["status"] == "blocked" for i in items),
                             failed=sum(i["status"] == "failed" for i in items),
                             all_verified=bool(success) and all(i["verify"]["passed"] for i in success))
    if not dry:
        for ext, data in report.build(result).items():
            (directory / ("印前质检明细."+ext)).write_bytes(data)
        db.save(directory / "manifest.json", result)
        privacy.record(result)
    return result


def exported(key, code):
    item = find(job(key), code)
    if item["status"] == "blocked":
        raise Problem("E_DPI_BLOCKED", item["message"], 409)
    if not item["filename"]:
        raise Problem("E_ITEM_NOT_FOUND", "此物料没有可下载文件", 404)
    path = safe_pdf(db.record_path(key, True).parent, item["filename"])
    if not path.is_file():
        raise Problem("E_ITEM_NOT_FOUND", "印前文件不存在", 404)
    return item, path


def verify_job(key):
    directory = db.record_path(key, True).parent
    checks = []
    for item in job(key)["items"]:
        if item["filename"]:
            path = safe_pdf(directory, item["filename"])
            checks.append(verify(path.read_bytes() if path.is_file() else b"", item, path.name))
    return dict(all_passed=bool(checks) and all(i["passed"] for i in checks), items=checks)


def bundle(key):
    manifest = db.record_path(key, True)
    buf = io.BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as archive:
        for item in job(key)["items"]:
            if item["filename"]:
                path = safe_pdf(manifest.parent, item["filename"])
                archive.writestr(path.name, path.read_bytes())
        for name in ["印前质检明细.xlsx", "印前质检明细.csv", "manifest.json"]:
            archive.writestr(name, (manifest.parent/name).read_bytes())
    return buf.getvalue()


def matched_file(key, code):
    art = find(dataset(key), code)["design"]
    if art["filename"]:
        path = original(key, code, Path(art["filename"]).suffix)
        if path.is_file():
            return path
    raise Problem("E_NOT_FOUND", "尚未配稿", 404)


def thumbnail(path, limit):
    if not 1 <= limit <= 4096:
        raise Problem(message="缩略图边长应在 1–4096 像素之间")
    with Image.open(path) as im:
        im.thumbnail((limit, limit))
        ImageOps.exif_transpose(im, in_place=True)
        buf = io.BytesIO()
        bleed.flatten(im, db.settings()["bg_color"]).save(buf, "JPEG", quality=85)
        return buf.getvalue()


def edit_item(key, code, patch):
    import math
    ds = dataset(key)
    item = find(ds, code)
    if not patch:
        raise Problem(message="请填写规格")
    for field, value in patch.items():
        if field in ("width_mm", "height_mm", "bleed_mm"):
            valid = type(value) in (int, float) and 0 <= value <= 1e12 and math.isfinite(value)
            valid = valid and (field == "bleed_mm" or value > 0)
        elif field in ("material", "finish"):
            valid = isinstance(value, str) and (field == "finish" or value.strip())
        else:
            valid = field == "tier" and isinstance(value, str) and value in db.settings()["tiers"]
        if not valid:
            raise Problem(message=f"规格字段无效：{field}", status=422)
        item[field] = value.strip() if isinstance(value, str) else value
    if "bleed_mm" in patch:
        item["bleed_default"] = False
    elif item["bleed_default"]:
        item["bleed_mm"] = db.settings()["tiers"][item["tier"]]["bleed_mm"]
    db.save(db.record_path(key), ds)
    return ds
