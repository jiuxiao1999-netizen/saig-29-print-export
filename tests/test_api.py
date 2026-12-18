import io
import json
from urllib.parse import unquote
from zipfile import ZipFile

import pytest
from PIL import Image
from pdfminer.high_level import extract_text

from backend import config
from backend.excel_io import read_xlsx, read_csv
from backend.pdf import preview


def test_root_health_and_missing_ui(monkeypatch,client,space):
    ok=client.get("/api/health").json()
    assert ok["ok"] and ok["font_ok"] and ok["offline_only"] and ok["var_writable"]
    assert client.get("/").status_code==200
    if (config.FRONT/"app.js").is_file():
        assert client.get("/static/app.js").status_code==200
    monkeypatch.setattr(config,"FRONT",space)
    resp=client.get("/")
    assert resp.status_code==200 and "构建中" in resp.text


@pytest.mark.parametrize("path,status", [("/api/health",200),("/api/datasets/nonexistent",404),
                                         ("/api/jobs/missing",404),("/api/privacy/purge",405)])
def test_headers_errors(client,path,status):
    r=client.get(path)
    assert r.status_code==status
    assert r.headers["referrer-policy"]=="no-referrer"
    assert r.headers["cache-control"]=="no-store"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"]=="nosniff"
    if status!=200:
        assert set(r.json()["error"])=={"code","message","details"}


def test_sample_indices_and_downloads(client):
    designs=client.get("/api/samples/designs").json()["designs"]
    assert len(designs)==11 and designs[-1]["sample_key"]=="sample_hn_test_low"
    assert designs[6]["original_px"]==[7110,14220]
    assert client.get(designs[9]["file_url"]).content.startswith(b"\x89PNG")
    tables=client.get("/api/samples/tables").json()["tables"]
    assert [t["item_count"] for t in tables]==[10,6]
    for t in tables:
        data=client.get(t["file_url"]).content
        assert len(next(iter(read_xlsx(data).values())))==1+t["item_count"]
    ds=client.post("/api/datasets/import",files={"sample_table_key":(None,"table_bagong_outdoor")}).json()
    assert ds["item_count"]==6 and ds["compat_profile"]=="builtin"
    assert any(max(m["width_mm"],m["height_mm"])>5080 for m in ds["items"])


def test_multiple_uploads_atomic_validation(client,summit,tiny):
    path="/api/datasets/"+summit["dataset_id"]
    form=[("material_codes[]",(None,k)) for k in ["HN-M01","HN-M02"]]
    bad=client.post(path+"/designs",files=form+[("files[]",("1.png",tiny)),("files[]",("2.png",b"bad"))])
    assert bad.status_code==422 and bad.json()["error"]["code"]=="E_IMAGE_DECODE"
    assert client.get(path).json()["items"][0]["design"]["status"]=="none"
    good=client.post(path+"/designs",files=form+[("files[]",(name,tiny)) for name in ["1.png","2.png"]])
    assert [i["design"]["filename"] for i in good.json()["items"][:2]]==["1.png","2.png"]
    assert client.get("/api/datasets").json()["datasets"][0]["item_count"]==10
    assert client.delete(path).status_code==200 and client.get(path).status_code==404


def test_rejects_invalid_parameters_and_sizes(client,single):
    assert client.post("/api/jobs",json={"dataset_id":single,"bleed_mode":"stretch"}).status_code==400
    assert client.post("/api/jobs",json={"dataset_id":single,"bg_color":"red"}).status_code==400
    assert client.post("/api/datasets/import",files={"file":("x.csv",b"0"*(10*1024**2+1))}).status_code==413
    r=client.post("/api/designs/upload",content=b"",headers={"content-length":str(61*1024**2)})
    assert r.status_code==413 and r.json()["error"]["code"]=="E_FILE_TOO_LARGE"
    assert client.post("/api/designs/upload",files={"file":("x.svg",b"bad")}).status_code==415


def test_batch_and_download_contract(client,summit,space):
    key=summit["dataset_id"]
    path="/api/datasets/"+key+"/designs"
    assignment=dict(material_code="HN-M02",source="builtin",sample_key="sample_hn_test_low")
    assert client.post(path,files={k:(None,v) for k,v in assignment.items()}).status_code==200
    body=dict(dataset_id=key,use_builtin_samples=True)
    qc=client.post("/api/qc/preview",json=body).json()
    assert len(qc["items"])==10 and not list((space/"exports").iterdir())
    low_qc=qc["items"][1]["qc"]
    assert low_qc["source_dpi_x"]==pytest.approx(2.032)
    assert low_qc["min_dpi"]==pytest.approx(322*25.4/4010,abs=.0001)
    strict=client.post("/api/jobs",json={**body,"strict_mode":True,"allow_low_dpi":True}).json()
    assert strict["summary"]==dict(total=10,exported=9,warn=1,blocked=1,failed=0,all_verified=True)
    assert strict["items"][1]["error_code"]=="E_DPI_BLOCKED"
    old="/api/jobs/"+strict["job_id"]
    assert client.get(old+"/items/HN-M02/pdf").status_code==409
    assert len(client.get(old+"/verify").json()["items"])==9
    relaxed=client.post("/api/jobs",json={**body,"strict_mode":False,"allow_low_dpi":True}).json()
    assert relaxed["summary"]["exported"]==10 and relaxed["summary"]["all_verified"]
    low=relaxed["items"][1]
    assert low["status"]=="exported_with_warning" and low["qc"]["status"]=="FAIL"
    job="/api/jobs/"+relaxed["job_id"]
    pdf=client.get(low["urls"]["pdf"])
    assert pdf.headers["content-type"]=="application/pdf"
    assert unquote(pdf.headers["content-disposition"])=="attachment; filename*=UTF-8''"+low["filename"]
    assert "DPI 2.04 FAIL" in extract_text(io.BytesIO(pdf.content))
    assert client.get(job).json()==relaxed
    with ZipFile(io.BytesIO(client.get(job+"/bundle.zip").content)) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist())==13
        assert set(archive.namelist())=={i["filename"] for i in relaxed["items"]}|{
            "印前质检明细.xlsx","印前质检明细.csv","manifest.json"}
        assert json.loads(archive.read("manifest.json"))==relaxed
        assert archive.read(low["filename"])==pdf.content
        for ext in ("xlsx","csv"):
            data=archive.read("印前质检明细."+ext)
            assert data==client.get(job+"/report."+ext).content
            rows=read_xlsx(data)["印前质检明细"] if ext=="xlsx" else read_csv(data)
            assert len(rows)==11 and "FAIL" in rows[2] and "PASS" in rows[1]
    assert client.get(job+"/verify").json()["all_passed"]
    assert client.get("/api/audit/stats").json()["dpi_distribution"]=={"PASS":18,"WARN":0,"FAIL":2}


@pytest.mark.parametrize("mode",["mirror","cover","contain"])
def test_real_pdfium_preview_and_overlay(client,summit,mode):
    body={"dataset_id":summit["dataset_id"],"items":[{"material_code":"HN-M10","sample_key":"sample_hn_m10",
                                                     "bleed_mode":mode}]}
    if mode=="cover":
        blocked=client.post("/api/jobs",json=body).json()["items"][0]
        assert blocked["error_code"]=="E_DPI_BLOCKED" and blocked["qc"]["status"]=="WARN"
        body["strict_mode"]=False
    item=client.post("/api/jobs",json=body).json()["items"][0]
    path=item["urls"]["preview_png"]
    normal=client.get(path+"?dpi=96")
    assert normal.status_code==200 and normal.headers["x-preview-renderer"]=="pypdfium2"
    assert unquote(normal.headers["x-rendered-from"])==item["filename"]
    with Image.open(io.BytesIO(normal.content)) as im:
        assert list(im.size)==json.loads(normal.headers["x-preview-size"])
        assert im.width/im.height==pytest.approx(124/164,abs=.005)
    custom=client.get(path+"?dpi=96&overlay=trim,bleed,media,safe")
    assert custom.status_code==200 and custom.content!=normal.content
    with Image.open(io.BytesIO(custom.content)) as im:
        assert im.getpixel((0,0))==(102,112,133)
    assert client.get(path+"?focus=0.4,0.6,3").content!=normal.content
    assert client.get(path+"?overlay=bad").status_code==400
    assert client.get(path+"?dpi=0").status_code==400


def test_fallback_renders_embedded_pixels(client,single,monkeypatch):
    r=client.post("/api/jobs",json={"dataset_id":single}).json()["items"][0]
    monkeypatch.setattr(preview,"load_pdfium",lambda:None)
    png=client.get(r["urls"]["preview_png"])
    assert png.headers["x-preview-renderer"]=="local-pdf-streams"
    with Image.open(io.BytesIO(png.content)) as im:
        assert im.getpixel((im.width//2,im.height//2))==pytest.approx((71,165,131),abs=3)


def test_verify_and_preview_reject_changed_pdf(client,single,space):
    job=client.post("/api/jobs",json={"dataset_id":single}).json()
    item=job["items"][0]
    path=space/"exports"/job["job_id"]/item["filename"]
    path.write_bytes(path.read_bytes()[:-8])
    assert not client.get("/api/jobs/"+job["job_id"]+"/verify").json()["all_passed"]
    assert client.get(item["urls"]["preview_png"]).json()["error"]["code"]=="E_PDF_VERIFY_FAILED"


def test_no_usable_font_stops_output(client,single,monkeypatch):
    from backend.pdf import fonts
    monkeypatch.setattr(fonts,"FONTS",())
    assert client.get("/api/health").json()["font_ok"] is False
    result=client.post("/api/jobs",json={"dataset_id":single})
    assert result.status_code==500 and result.json()["error"]["code"]=="E_FONT_MISSING"


def test_low_resolution_override_is_limited_to_warning_mode(client,summit):
    pick={"material_code":"HN-M02","sample_key":"sample_hn_test_low","allow_low_dpi":True}
    body={"dataset_id":summit["dataset_id"],"items":[pick],"strict_mode":True}
    assert client.post("/api/jobs",json=body).json()["items"][0]["status"]=="blocked"
    body["strict_mode"]=False
    body["fail_hard"]=True
    assert client.post("/api/jobs",json=body).json()["items"][0]["status"]=="blocked"
    body["fail_hard"]=False
    assert client.post("/api/jobs",json=body).json()["items"][0]["status"]=="exported_with_warning"
    pick["allow_low_dpi"]=False
    assert client.post("/api/jobs",json=body).json()["items"][0]["status"]=="blocked"


def test_art_thumbnails(client, summit, single):
    assert client.get(f"/api/datasets/{summit['dataset_id']}/designs/HN-M01/file?max=180").status_code == 404
    for url in (f"/api/datasets/{single}/designs/TEST-9/file", "/api/samples/designs/sample_hn_test_low/file"):
        res = client.get(url+"?max=160")
        assert res.headers["content-type"] == "image/jpeg"
        assert max(Image.open(io.BytesIO(res.content)).size) == 160


def test_patch_specs(client, single):
    root = f"/api/datasets/{single}"
    url = root+"/items/TEST-9"
    for bad in ({"width_mm":0}, {"material":" "}, {"bleed_mm":-1}, {"design":{}}):
        assert client.patch(url, json=bad).status_code == 422
    data = dict(width_mm=55.5, height_mm=37, material="纸", finish="", bleed_mm=0)
    result = client.patch(url, json=data).json()
    assert result == client.get(root).json()
    assert data.items() <= result["items"][0].items() and not result["items"][0]["bleed_default"]
