from backend import storage as db
from backend.config import ROOT


def test_verified_purge_removes_all_artifacts_preserves_settings_and_audit(client,single,space):
    assert client.put("/api/settings",json={"strict_mode":False}).status_code==200
    job=client.post("/api/jobs",json={"dataset_id":single}).json()
    (space/"tmp"/"part").write_bytes(b"data")
    status=client.get("/api/privacy/status").json()
    assert status["outbound_requests"]==0 and status["offline_only"]
    assert status["network_policy_mode"]=="loopback_csp_enforced"
    assert status["network_metrics_available"] is False and "outbound_blocked_since_start" not in status
    assert status["total_bytes"]>0 and str(ROOT) not in str(status)
    assert all(folder["files"] for folder in status["data_dirs"])
    response=client.post("/api/privacy/purge",json={"keep_settings":True})
    result=response.json()
    assert result["verified_zero"] is True and result["purged_bytes"]==status["total_bytes"]
    assert result["purged_files"]==status["total_files"]
    for label in db.DIRS:
        assert (space/label).is_dir() and not list((space/label).rglob("*"))
    for path in ["/api/jobs","/api/jobs/"+job["job_id"],job["items"][0]["urls"]["pdf"],"/api/datasets/"+single]:
        assert client.get(path).status_code==404
    assert client.get("/api/settings").json()["strict_mode"] is False
    after=client.get("/api/privacy/status").json()
    assert after["total_files"]==after["total_bytes"]==0
    assert after["purge_count"]==status["purge_count"]+1
    stats=client.get("/api/audit/stats").json()
    assert stats["total_jobs"]==stats["purge_count"]==1 and "TEST-9" not in str(stats)
    assert client.post("/api/privacy/purge").json()["purged_files"]==0


def test_purge_detects_residue(client,space,monkeypatch):
    (space/"tmp"/"hold").write_bytes(b"test")
    monkeypatch.setattr(db,"remove_child",lambda a,b:None)
    r=client.post("/api/privacy/purge")
    assert r.status_code==500 and r.json()["error"]["code"]=="E_PURGE_VERIFY_FAILED"


def test_symlink_is_not_followed(client,space):
    guard=space/"guard"
    guard.mkdir()
    (guard/"keep").write_bytes(b"ok")
    (space/"tmp"/"link").symlink_to(guard,target_is_directory=True)
    assert client.post("/api/privacy/purge").json()["verified_zero"]
    assert (guard/"keep").read_bytes()==b"ok"
