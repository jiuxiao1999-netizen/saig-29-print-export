"""Loopback-only FastAPI application. The ASGI server is launched by scripts/run.sh."""
import json
import os
import platform
from threading import BoundedSemaphore
import re
from email import policy
from email.parser import BytesHeaderParser
from urllib.parse import parse_qsl, quote, unquote

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

from . import config, privacy, service, storage as db
from .config import MAX_IMAGE_BYTES, MAX_TABLE_BYTES, TABLE_INDEX, VERSION, Problem
from .models import JobRequest, update_settings
from .pdf import fonts

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
db.init()
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                               "script-src 'self'; connect-src 'self'; font-src 'self'; frame-src 'self' blob:; "
                               "object-src 'self'; base-uri 'self'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def error(problem):
    return JSONResponse({"error": dict(code=problem.code, message=problem.message, details=problem.details)},
                        status_code=problem.status, headers=HEADERS)


LOOPBACK_ORIGIN_RE = re.compile(
    r"^https?://(127\.0\.0\.1|localhost|\[::1\]|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.localhost)(?::\d+)?$",
    re.IGNORECASE,
)


@app.middleware("http")
async def headers(request, call_next):
    origin = request.headers.get("origin")
    allowed_extra = {o.strip() for o in os.getenv("PRINTPREP_ALLOWED_ORIGINS", "").split(",") if o.strip()}
    if origin and origin not in allowed_extra and not LOOPBACK_ORIGIN_RE.match(origin):
        return error(Problem(message="只允许本机同源请求"))
    try:
        response = await call_next(request)
    except Exception:
        return error(Problem("E_INTERNAL", "处理失败，请检查文件和本地存储", 500))
    response.headers.update(HEADERS)
    return response


@app.exception_handler(Problem)
async def domain_exception(request, exc):
    return error(exc)


@app.exception_handler(RequestValidationError)
async def validation_exception(request, exc):
    return error(Problem())


@app.exception_handler(HTTPException)
async def http_exception(request, exc):
    if exc.status_code == 405:
        return error(Problem("E_METHOD", "不支持此请求方式", 405))
    return error(Problem("E_NOT_FOUND", "资源不存在", 404))


def download(data, name, mime):
    return Response(data, media_type=mime, headers={"Content-Disposition": "attachment; filename*=UTF-8''"+quote(name,safe="")})


async def fields(request, limit=MAX_IMAGE_BYTES):
    """Parse file bytes verbatim, using the stdlib MIME parser for part headers only."""
    ct = request.headers.get("content-type", "")
    cap = limit * (20 if request.url.path.endswith("/designs") else 1) + 65536
    if int(request.headers.get("content-length", "0")) > cap:
        raise Problem("E_FILE_TOO_LARGE", "上传文件超出限制", 413)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > cap:
            raise Problem("E_FILE_TOO_LARGE", "上传文件超出限制", 413)
    if "application/json" in ct:
        try:
            values = json.loads(body)
            if isinstance(values, dict) and all(isinstance(v, str) for v in values.values()):
                return values, []
        except ValueError:
            pass
        raise Problem()
    if "application/x-www-form-urlencoded" in ct:
        return dict(parse_qsl(body.decode("utf8"))), []
    parser = BytesHeaderParser(policy=policy.default)
    boundary = parser.parsebytes(b"Content-Type: " + ct.encode()).get_boundary()
    if not boundary or len(boundary) > 200:
        raise Problem(message="缺少有效的上传表单")
    parts = re.split(rb"(?:^|\r\n)--"+re.escape(boundary.encode())+rb"(?:--|\r\n)", bytes(body))
    values, files = {}, []
    for part in parts[1:-1]:
        header, separator, data = part.partition(b"\r\n\r\n")
        if not separator or len(header)>16384:
            raise Problem()
        meta = parser.parsebytes(header+b"\r\n\r\n")
        key = meta.get_param("name", header="content-disposition")
        name = meta.get_filename()
        if name is not None and key in ("file", "files", "files[]"):
            if len(data) > limit:
                raise Problem("E_FILE_TOO_LARGE", "上传文件超出限制", 413)
            files.append((unquote(name), data))
        elif key:
            try:
                value = data.decode("utf8")
            except UnicodeDecodeError:
                raise Problem() from None
            if key in ("material_codes", "material_codes[]"):
                values.setdefault("material_codes", []).append(value)
            else:
                values[key] = value
    return values, files


@app.get("/")
def index():
    path = config.FRONT / "index.html"
    return FileResponse(path) if path.is_file() else HTMLResponse("<!doctype html><meta charset=utf-8>蜂鸟创意 · 印前服务已启动，前端构建中。")


@app.get("/api/health")
def health():
    ok, writable = fonts.ready(), os.access(db.BASE, os.W_OK)
    return dict(ok=ok and writable, version=VERSION, engine_version=VERSION, offline_only=True,
                font_ok=ok, var_writable=writable, python_version=platform.python_version())


@app.get("/api/settings")
def get_settings():
    return db.settings()


@app.put("/api/settings")
def put_settings(patch: dict):
    with db.LOCK:
        settings = update_settings(db.settings(), patch)
        db.save(db.BASE / "settings.json", settings)
        return settings


@app.get("/api/tiers")
def tiers():
    return dict(tiers=db.settings()["tiers"])


@app.get("/api/samples/tables")
def tables():
    return dict(tables=[dict(table_key=k, key=k, name=name, filename=name+".xlsx", item_count=count,
                             file_url=f"/api/samples/tables/{k}/file") for k,(name,count) in TABLE_INDEX.items()])


@app.get("/api/samples/tables/{key}/file")
def table(key: str):
    path = service.table_file(key)
    return download(path.read_bytes(), path.name, XLSX)


@app.get("/api/samples/designs")
def designs():
    return dict(designs=list(service.design_index().values()))


@app.get("/api/samples/designs/{key}/file")
def design(key: str, max: int | None = None):
    return artwork(service.sample_file(key), max)


image_slots = BoundedSemaphore(2)


def artwork(path, limit):
    if limit is None:
        return FileResponse(path)
    with image_slots:
        return Response(service.thumbnail(path, limit), media_type="image/jpeg")


@app.get("/api/datasets/{key}/designs/{code}/file")
def matched(key: str, code: str, max: int | None = None):
    with db.LOCK:
        path = service.matched_file(key, code)
    return artwork(path, max)


@app.patch("/api/datasets/{key}/items/{code}")
def edit(key: str, code: str, patch: dict):
    with db.LOCK:
        return service.edit_item(key, code, patch)


@app.post("/api/datasets/import")
async def import_table(request: Request):
    data, files = await fields(request, MAX_TABLE_BYTES)
    key = data.get("sample_table_key") or data.get("table_key")
    if key:
        path = service.table_file(key)
        files = [(path.name, path.read_bytes())]
    if len(files) != 1:
        raise Problem(message="请选择一份尺寸表")
    with db.LOCK:
        return service.import_table(*files[0], data.get("format_hint", "auto"), bool(key))


@app.get("/api/datasets")
def datasets():
    with db.LOCK:
        return dict(datasets=[{k:v for k,v in db.read(path).items() if k!="items"}
                              for path in db.folder("datasets").glob("ds_*.json")])


@app.get("/api/datasets/{key}")
def dataset(key: str):
    with db.LOCK:
        return service.dataset(key)


@app.delete("/api/datasets/{key}")
def delete(key: str):
    with db.LOCK:
        db.record_path(key).unlink()
        root = db.folder("uploads")
        db.remove_child(root, root/key)
        return dict(deleted=True, dataset_id=key)


@app.post("/api/datasets/{key}/designs")
async def assign(key: str, request: Request):
    data, files = await fields(request)
    codes = data.get("material_codes") or [data.get("material_code")]
    with db.LOCK:
        return service.assign(service.dataset(key), codes, files, data.get("sample_key"))


@app.post("/api/designs/upload")
async def upload(request: Request):
    data, files = await fields(request)
    if len(files) != 1:
        raise Problem(message="请上传一张设计稿")
    data.setdefault("material_code", "M01")
    data.setdefault("name", "单件设计稿")
    with db.LOCK:
        ds = service.import_table("单件设计稿.json", json.dumps([data]).encode(), persist=False)
        item = ds["items"][0]
        service.assign(ds, [item["material_code"]], files)
        return dict(dataset_id=ds["dataset_id"], item=item)


@app.post("/api/qc/preview")
def qc(req: JobRequest):
    with db.LOCK:
        return service.process(req, dry=True)


@app.post("/api/jobs")
def run(req: JobRequest):
    with db.LOCK:
        return service.process(req)


@app.get("/api/jobs")
def jobs():
    with db.LOCK:
        items = [{k:v for k,v in db.read(p).items() if k not in ("items", "settings")}
                 for p in db.folder("exports").glob("job_*/manifest.json")]
        if not items:
            raise Problem("E_JOB_NOT_FOUND", "暂无作业", 404)
        return dict(jobs=items)


@app.get("/api/jobs/{key}")
def job(key: str):
    with db.LOCK:
        return service.job(key)


@app.get("/api/jobs/{key}/items/{code}/pdf")
def pdf(key: str, code: str):
    with db.LOCK:
        _, path = service.exported(key, code)
        return download(path.read_bytes(), path.name, "application/pdf")


@app.get("/api/jobs/{key}/items/{code}/preview.png")
def preview(key: str, code: str, dpi: int=96, overlay: str="", focus: str=""):
    from .pdf.preview import render
    with db.LOCK:
        item, path = service.exported(key, code)
        blob, size, renderer = render(path.read_bytes(), item, dpi, overlay, focus)
        return Response(blob, media_type="image/png",
                        headers={"X-Rendered-From": quote(path.name, safe=""), "X-Preview-Size": json.dumps(size),
                                 "X-Preview-Renderer": renderer})


@app.get("/api/jobs/{key}/verify")
def verify(key: str):
    with db.LOCK:
        return service.verify_job(key)


@app.get("/api/jobs/{key}/bundle.zip")
def bundle(key: str):
    with db.LOCK:
        return download(service.bundle(key), key+".zip", "application/zip")


@app.get("/api/jobs/{key}/report.{ext}")
def report(key: str, ext: str):
    if ext not in ("xlsx","csv"):
        raise Problem("E_NOT_FOUND", "报表不存在", 404)
    with db.LOCK:
        path = db.record_path(key, True).parent / ("印前质检明细."+ext)
        return download(path.read_bytes(), path.name, XLSX if ext=="xlsx" else "text/csv; charset=utf-8")


@app.get("/api/privacy/status")
def status():
    with db.LOCK:
        return privacy.status()


@app.post("/api/privacy/purge")
def purge():
    with db.LOCK:
        return privacy.purge()


@app.get("/api/audit/stats")
def stats():
    with db.LOCK:
        return privacy.stats()


app.mount("/static", StaticFiles(directory=config.FRONT, check_dir=False), name="static")
