"""All mutable data lives under the local var directory."""
import json
import re
import shutil
from pathlib import Path
from threading import RLock
from uuid import uuid4

from .config import ROOT, Problem, now
from .models import update_settings

BASE = ROOT / "var"
DIRS = ("uploads", "exports", "datasets", "tmp")
LOCK = RLock()
AUDIT = dict(total_jobs=0, total_items=0, exported=0, dpi_distribution={"PASS": 0, "WARN": 0, "FAIL": 0},
             purge_count=0, last_purged_at=None)


def folder(label):
    path = BASE / label
    if label not in DIRS or BASE.is_symlink() or path.is_symlink() or not BASE.resolve().is_relative_to(ROOT / "var"):
        raise Problem("E_PATH_TRAVERSAL", "存储目录异常")
    path.mkdir(parents=True, exist_ok=True)
    return path


def init():
    for label in DIRS:
        folder(label)
    if not (BASE / "settings.json").exists():
        save(BASE / "settings.json", update_settings({}, {}))
    if not (BASE / "audit.json").exists():
        save(BASE / "audit.json", AUDIT)


def save(path, data):
    if not path.resolve().is_relative_to(BASE.resolve()) or path.is_symlink():
        raise Problem("E_PATH_TRAVERSAL", "禁止写出数据区")
    tmp = folder("tmp") / uuid4().hex
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def read(path):
    if not path.resolve().is_relative_to(BASE.resolve()) or path.is_symlink():
        raise Problem("E_PATH_TRAVERSAL", "数据路径异常")
    return json.loads(path.read_text(encoding="utf8"))


def settings():
    return read(BASE / "settings.json")


def make_id(prefix):
    return f"{prefix}_{now()[:10].replace('-', '')}_{uuid4().hex[:12]}"


def record_path(key, job=False):
    label, prefix = ("exports", "job") if job else ("datasets", "ds")
    root = folder(label)
    if re.fullmatch(prefix + r"_\d{8}_[0-9a-f]{12}", key):
        path = root / key / "manifest.json" if job else root / (key + ".json")
        if path.is_file() and path.resolve() == path.absolute():
            return path
    if job:
        raise Problem("E_JOB_NOT_FOUND", "找不到此作业", 404)
    raise Problem("E_DATASET_NOT_FOUND", "找不到此数据集", 404)


def remove_child(root: Path, path: Path):
    if root not in [folder(k) for k in DIRS] or path.parent != root:
        raise Problem("E_PATH_TRAVERSAL", "禁止清理非数据目录")
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
