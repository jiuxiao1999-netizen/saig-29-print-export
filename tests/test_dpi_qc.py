import pytest
from backend.pdf.dpi import inspect


@pytest.mark.parametrize("threshold,value,status", [
    (72,72,"PASS"),(72,71.9,"WARN"),(72,54,"WARN"),(72,53.9,"FAIL"),
    (150,150,"PASS"),(150,112.5,"WARN"),(150,112.4,"FAIL"),
    (300,300,"PASS"),(300,225,"WARN"),(300,224.9,"FAIL")])
def test_boundaries(threshold,value,status):
    qc=inspect([round(value*10)]*2,dict(width_mm=254,height_mm=254,tier="test"),threshold)
    assert qc["status"]==status and qc["required_px"]==[threshold*10]*2
    assert qc["min_dpi"]==value and qc["safe_zone_mm"]==8


def test_full_size_not_output_scale():
    qc=inspect([17008,8504],dict(width_mm=6000,height_mm=3000,tier="large_format"),72)
    assert qc["status"]=="PASS" and qc["required_px"]==[17008,8504]
    assert qc["min_dpi"]==pytest.approx(72,abs=.01)
    assert qc["safe_zone_mm"]==90 and qc["safe_zone_ok"]


@pytest.mark.parametrize("px,status", [((102,100),"PASS"),((103,100),"WARN"),((10,30),"FAIL")])
def test_aspect_flags(px,status):
    qc=inspect(px,dict(width_mm=25.4,height_mm=25.4,tier="x"),72)
    assert qc["status"]==status
    assert ("ASPECT_MISMATCH" in qc["flags"])==(status!="PASS")


def test_safe_area_cannot_fit():
    q=inspect((100,100),dict(width_mm=6,height_mm=6,tier="x"),72)
    assert not q["safe_zone_ok"] and "SAFE_ZONE_TOO_SMALL" in q["flags"]


def test_threshold_persisted_and_takes_effect(client,single):
    body=dict(dataset_id=single)
    assert client.post("/api/qc/preview",json=body).json()["items"][0]["qc"]["status"]=="PASS"
    patch={"tiers":{"fine_print":{"dpi_threshold":320,"bleed_mm":4}}}
    assert client.put("/api/settings",json=patch).status_code==200
    assert client.get("/api/settings").json()["tiers"]["fine_print"]["dpi_threshold"]==320
    item=client.post("/api/jobs",json=body).json()["items"][0]
    assert item["status"]=="blocked" and item["error_code"]=="E_DPI_BLOCKED"
    assert item["qc"]["status"]=="WARN" and item["bleed_mm"]==4
    item=client.post("/api/jobs",json={**body,"strict_mode":False}).json()["items"][0]
    assert item["status"]=="exported_with_warning" and item["verify"]["passed"]


@pytest.mark.parametrize("key,dpi",[("fine_print",71),("fine_print",601),("indoor_photo",49),
                                    ("indoor_photo",301),("large_format",29),("large_format",151)])
def test_invalid_threshold_no_partial_write(client,key,dpi):
    old=client.get("/api/settings").json()
    r=client.put("/api/settings",json={"strict_mode":False,"tiers":{key:{"dpi_threshold":dpi}}})
    assert r.status_code==400 and r.json()["error"]["code"]=="E_SETTINGS_INVALID"
    assert client.get("/api/settings").json()==old
