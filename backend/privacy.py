from . import storage as db
from .config import Problem, now


def stats():
    a = db.read(db.BASE / "audit.json")
    return dict(a, success_rate=round(a["exported"] / max(1, a["total_items"]), 4))


def record(job):
    a = db.read(db.BASE / "audit.json")
    a["total_jobs"] += 1
    a["total_items"] += len(job["items"])
    a["exported"] += job["summary"]["exported"]
    for item in job["items"]:
        if item.get("qc"):
            a["dpi_distribution"][item["qc"]["status"]] += 1
    db.save(db.BASE / "audit.json", a)


def status():
    data = []
    for label in db.DIRS:
        sizes = [p.stat().st_size for p in db.folder(label).rglob("*") if not p.is_symlink() and p.is_file()]
        data.append(dict(path_label=label, files=len(sizes), bytes=sum(sizes)))
    a = stats()
    # outbound_requests is the legacy policy value. No traffic meter is installed.
    return dict(offline_only=True, network_policy_mode="loopback_csp_enforced",
                network_metrics_available=False, outbound_requests=0, bind="127.0.0.1:8729",
                data_dirs=data, total_files=sum(d["files"] for d in data), total_bytes=sum(d["bytes"] for d in data),
                purge_count=a["purge_count"], last_purged_at=a["last_purged_at"],
                policy=["PDF 元数据不含本机路径",
                        "一键清空后物理复核目录为空", "上传设计稿仅存于本机 var/ 目录"])


def purge():
    before = status()
    try:
        for label in db.DIRS:
            root = db.folder(label)
            for child in root.iterdir():
                db.remove_child(root, child)
        if any(any(db.folder(label).rglob("*")) for label in db.DIRS):
            raise OSError
    except OSError:
        raise Problem("E_PURGE_VERIFY_FAILED", "清零复核未通过", 500) from None
    audit = db.read(db.BASE / "audit.json")
    audit.update(purge_count=audit["purge_count"] + 1, last_purged_at=now())
    db.save(db.BASE / "audit.json", audit)
    return dict(purged_files=before["total_files"], purged_bytes=before["total_bytes"],
                verified_zero=True, targets=list(db.DIRS))
