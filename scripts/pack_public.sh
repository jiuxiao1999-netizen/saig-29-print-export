#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec python3 -B -c '
import io, os, re, subprocess, sys, zipfile, zlib
from pathlib import Path
from urllib.parse import unquote

dest = Path("/tmp/pub-ceo-order29")
name = "SAIG_29_公开交付包.zip"
paths = set()
def include(path):
    f=Path(path)
    if not f.is_file() or f.resolve()!=Path.cwd()/f or f.stat().st_size==0:
        raise SystemExit("缺失、空文件或路径异常 · "+str(f))
    paths.add(f)

for path in (".gitignore","README.md","frontend/index.html","frontend/app.js","frontend/style.css",
             "deliverables/SAIG_29_一页交付说明.pdf","deliverables/ONE_PAGE_GUIDE.md",
             "deliverables/DEMO_SCRIPT_5MIN.md","deliverables/samples/preview_contact_sheet.png"):
    include(path)
for path in ("setup_offline.sh","run.sh","generate_samples.py","generate_tables.py",
             "build_sample_pdfs.py","smoke_e2e.mjs","make_one_pager.mjs","demo_5min.sh","pack_public.sh"):
    include("scripts/"+path)
for module in ("__init__","app","config","models","naming","storage","service","privacy",
               "excel_io","importer","report","pdf/__init__","pdf/bleed","pdf/dpi",
               "pdf/engine","pdf/fonts","pdf/preview","pdf/verify_pdf","pdf/writer"):
    include("backend/"+module+".py")
tests=[p for p in Path("tests").glob("*.py") if re.fullmatch(r"(?:__init__|test_[a-z0-9_]+|conftest)\.py",p.name)]
if not any(p.name.startswith("test_") for p in tests):
    raise SystemExit("缺少后端测试")
for test in tests:
    include(test)
for data in ("峰会标准10项.xlsx","峰会标准10项.csv","巴公房子户外示例.xlsx","巴公房子户外示例.csv",
             "参考_兼容26物料清单.xlsx","参考_兼容27报价单.xlsx"):
    include("deliverables/tables/"+data)
for i,subject in enumerate(("主舞台背景板","签到墙","桁架喷绘","X展架","易拉宝","吊旗","导视牌","手举牌","桌卡","工作证"),1):
    stem=f"HN-M{i:02}_{subject}"
    include("deliverables/samples/"+stem+".png")
    pdfs=list(Path("deliverables/sample_pdfs").glob(stem+"_*.pdf"))
    if len(pdfs)!=1:
        raise SystemExit("缺少样本或存在同编号多份 PDF · "+stem)
    include(pdfs[0])
include("deliverables/samples/HN-TEST-LOW_签到墙低分测试.png")
for shot in ("01_工作台导入尺寸表","02_物料清单与设计稿匹配_低分拦截",
             "03_一键出片结果与质检汇总","04_真实PDF叠线放大镜检视_1比10主背景板",
             "05_带警示放行输出对比","06_材质档位与命名规则后台",
             "07_隐私与本地隔离中心","08_清空清零核验完成"):
    include("deliverables/screenshots/"+shot+".png")

checks = [
    ("本机路径",rb"(?i)/(?:Users|private|home|Volumes|root|var/folders)/|file:\x2f\x2f|[a-z]:\\(?:Users|Documents)\\"),
    ("环境文件", rb"(?i)\x2eenv\b"),
    ("密钥",rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[a-zA-Z0-9_-]{16,}|gh[pousr]_[a-zA-Z0-9]{20,}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{12,})"),
    ("凭据",rb"(?i)\b(?:api[_-]?key|access[_-]?token|password|secret|auth[_-]?token|authorization)\b[\"\x27]?\s*[:=]\s*[\"\x27]?[^\s\"\x27,;]{4,}|bearer\s+[a-z0-9._-]{8,}|@(?:localhost|127\.0\.0\.1)"),
    ("外部链接",rb"(?i)\b(?:https?|wss?|ftp)://(?!127\.0\.0\.1:8729(?:[/\s\x27\"`)]|$))|(?:src|href)\s*=\s*[\"\x27]//|url\(\s*[\"\x27]?//")
]
signals=[
    tuple(b"/"+part+b"/" for part in (b"users",b"private",b"home",b"volumes",b"root",b"var/folders"))+(b"file:",b":\\"),
    (b"."+b"env",),
    (b"-----begin",b"sk-",b"ghp_",b"gho_",b"ghu_",b"ghs_",b"ghr_",b"akia",b"xox"),
    (b"api_key",b"api-key",b"apikey",b"access",b"password",b"secret",b"auth",b"bearer",b"@"+b"localhost",b"@"+b"127.0.0.1"),
    (b"://",b"src",b"href",b"url(")
]
compiled=[(label,re.compile(rx),needles) for (label,rx),needles in zip(checks,signals)]
# Only XML vocabulary declarations and the schema type of a relationship are identifiers.
schema=re.compile(rb"\b(?:xmlns(?::[\w.-]+)?|Type|xsi:type)=\"https?://(?:www\.w3\.org|purl\.org|ns\.adobe\.com|schemas\.(?:openxmlformats|microsoft)\.org|schemas\.microsoft\.com)/[a-zA-Z0-9_#./-]+\"")
def scan(path, raw, xml=False):
    if b"%2f" in raw.lower():
        raw=re.sub(rb"(?i)%2f",b"/",raw)
    if xml and b"://" in raw:
        raw=schema.sub(b"",raw)
    lower=raw.lower()
    for label,rx,needles in compiled:
        if any(needle in lower for needle in needles) and rx.search(raw):
            raise SystemExit("脱敏检查中止 · "+label+" · "+str(path))

def check(f, data):
    scan(f,str(f).encode())
    scan(f,data, f.suffix==".pdf")
    if f.suffix==".xlsx":
        with zipfile.ZipFile(io.BytesIO(data)) as workbook:
            for part in workbook.namelist():
                scan(str(f)+"!"+part,workbook.read(part),True)
    elif f.suffix==".pdf":
        if not data.startswith(b"%PDF-"):
            raise SystemExit("PDF 文件头异常 · "+str(f))
        for m in re.finditer(rb"/FlateDecode(?:(?!endobj).){0,350}?\bstream\r?\n",data,re.S):
            z=zlib.decompressobj()
            chunk=z.decompress(data[m.end():],64*1024**2)
            if not z.eof:
                raise SystemExit("无法完整核验 PDF 流 · "+str(f))
            scan(f,chunk,True)
        for value in re.findall(rb"<[Ff][Ee][Ff][Ff]([0-9A-Fa-f]+)>",data):
            scan(f,bytes.fromhex(value.decode()).decode("utf-16-be").encode())
    elif f.suffix==".png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise SystemExit("PNG 文件头异常 · "+str(f))
    else:
        scan(f,unquote(data.decode("utf-8")).encode())

buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as out:
    for path in sorted(paths):
        data=path.read_bytes()
        check(path,data)
        info=zipfile.ZipInfo(str(path))
        info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=(0o100755 if path.suffix==".sh" else 0o100644)<<16
        out.writestr(info,data)
with zipfile.ZipFile(buf) as z:
    if z.testzip() or set(z.namelist())!={str(p) for p in paths}:
        raise SystemExit("ZIP 清单或 CRC 不符")
    for path in paths:
        if z.read(str(path)) != path.read_bytes():
            raise SystemExit("ZIP 与本地文件不一致 · "+str(path))
if dest.is_symlink() or (dest.exists() and (not dest.is_dir() or dest.stat().st_uid!=os.getuid())):
    raise SystemExit("输出路径异常")
if dest.exists():
    if any(p.is_symlink() or p.name!=name or not p.is_file() for p in dest.iterdir()):
        raise SystemExit("输出目录包含非本脚本产物，已停止")
    if (dest/name).exists():
        subprocess.run(["/usr/bin/trash",str(dest/name)],check=True)
else:
    dest.mkdir(mode=0o700)
with (dest/name).open("xb") as output:
    output.write(buf.getbuffer())
print("PASS · 脱敏扫描、白名单、逐文件比对与 CRC 通过 ·",len(paths),"项 ·",dest/name)
'
