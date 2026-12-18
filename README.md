# SAIG #29 · 设计稿一键出印刷文件

江岸区蜂鸟创意 · T05 活动与空间布置 · B 级 60 分

把活动尺寸表与设计稿按物料编号配对，按补出血后的实际绘制尺寸检查像素，批量生成带出血、矢量裁切线、套准标和中英文铭牌的单页 PDF。浏览器可直接检视成品页面，独立回读核验后下载 ZIP、质检双表和清单。全流程在本机完成，前端使用原生 HTML、CSS、JavaScript，无需构建。

[一页说明](deliverables/SAIG_29_一页交付说明.pdf) · [五分钟演示](deliverables/DEMO_SCRIPT_5MIN.md) · [示例稿总览](deliverables/samples/preview_contact_sheet.png) · [十份印刷样例](deliverables/sample_pdfs/)

## 启动

离线启动需 macOS 系统中文黑体和已备好 FastAPI、uvicorn、Pillow、xlsxwriter 的 Python 3.12 环境。公开包不含解释器、第三方库和字体。将示例路径换成本机已有的虚拟环境目录，在项目根目录运行。已有完整的项目内 `.venv` 时可省略第一行。

```sh
export PRINTPREP_SHARED_VENV="$HOME/printprep-python"
./scripts/setup_offline.sh && ./scripts/run.sh
```

浏览器打开 [印前工作台](http://127.0.0.1:8729/#/workbench)。本机监听固定为 `127.0.0.1:8729`，按 Ctrl+C 停止。另有 [规则后台](http://127.0.0.1:8729/#/settings) 和 [隐私中心](http://127.0.0.1:8729/#/privacy)。

- 本机实测环境为 macOS、Python 3.12.15、FastAPI 0.168.0、uvicorn 0.57.0、Pillow 13.0.0、xlsxwriter 3.3.6。可使用 STHeiti 或 Hiragino Sans GB。启动后通过 `GET /api/health` 查看引擎、字体与存储状态。示例预览优先用 pypdfium2 渲染，缺少该库时从成品 PDF 内容流本地解析，响应头 X-Preview-Renderer 指示来源。
- 脚本只使用本项目或指定的本地环境，无需联网、无需相邻项目。PDFium 不在该环境时可以指定 `PRINTPREP_PDF_SITE` 指向已有的 site-packages。
- 重拍截图与生成说明需 Node ≥ 20、playwright-core 1.66.1 和 Chrome。可通过 `CHROME_BIN` 指定本机 Chrome。离线将已有的 playwright-core 包放到本项目 `node_modules/playwright-core`。日常启动不依赖 Node。

## 五分钟体验

1. **导入**。点击「峰会标准10项」，或选择「巴公房子户外示例」查看六种户外尺寸。支持拖放或点击上传 XLSX、CSV、JSON，单表不超过 10 MB。
2. **配稿**。用峰会表点击「全部匹配示例稿」，十项应通过预检。自有物料可逐行选择示例或上传 PNG、JPG、JPEG、WEBP，每张不超过 60 MB。匹配内置稿会替换同编号的现有配稿。
3. **验证门禁**。注入低分测试稿，签到墙 HN-M02 将标为 FAIL。默认镜像延伸，在严格门禁下应导出 9 份、拦截 1 份。关闭门禁再出片，应导出 10 份并保留 FAIL 警示。每批最多 20 项。
4. **回读交付**。点击「检视」并切换 Trim、Bleed、Media、Safe 叠线。移动指针用 3.5× 放大镜看四角和铭牌。页面坐标原点在左下角，以纸面 mm 和 pt 显示。独立核验读取实际图稿像素和绘制矩阵，按缩尺还原并复算有效 DPI 与评级。警示放行的文件通过回读，表示警示与成品实测相符。ZIP 包含成功导出的 PDF、`印前质检明细.xlsx`、`印前质检明细.csv`、`manifest.json`，不含上传原稿。
5. **规则与隐私**。修改材质阈值和文件名模板并保存，后续作业采用新规则。先下载需保留的文件，再在隐私中心清空并二次确认。详细分段操作见[演示讲稿](deliverables/DEMO_SCRIPT_5MIN.md)。

## 导入兼容

| 文件来源 | 识别方式 | 示例 |
|---|---|---|
| #26 物料清单 | 从同名工作表读取编号、名称、材质和「宽 × 深 × 高 (m)」前两项，各乘 1000 | [参考表](deliverables/tables/参考_兼容26物料清单.xlsx) |
| #27 活动报价单 | 从同名工作表读取物料名称、规格长(m)、规格宽(m)，各乘 1000，忽略报价金额 | [参考表](deliverables/tables/参考_兼容27报价单.xlsx) |
| 通用表 | 物料编号、名称、成品宽(mm)、成品高(mm)、材质、后道工艺、档位、出血(mm)、色彩模式、数量 | [峰会标准表](deliverables/tables/峰会标准10项.xlsx) · [户外示例表](deliverables/tables/巴公房子户外示例.xlsx) |

JSON 可使用数组或 `{"items":[...]}`。宽、高与单边出血均保留小数毫米。建议标明单位，或用 `width_mm`、`height_mm`、`bleed_mm`。例如 90.4 × 130.4 mm 在文件名与铭牌中为 `90.4x130.4mm`。为兼容旧表，无单位的「宽」「高」两列均为个位数带小数时按米解释。跨订单仅通过导出文件交接，无需同时启动其他订单服务。核对缺尺寸、编号重复和档位推断提示后再配稿。

## 印前规则

| 默认档位 | 阈值 | 可调区间 | 默认单边出血 |
|---|---:|---:|---:|
| 精印类 | 300 DPI | 72–600 | 3 mm |
| 室内写真 | 150 DPI | 50–300 | 3 mm |
| 大幅喷绘 | 72 DPI | 30–150 | 5 mm |

- 有效 DPI 按最终嵌入的图稿像素 × 25.4 ÷ 含出血实物毫米数逐轴计算，取较低值。原稿 DPI 单独保留。最低像素向上取整，满出血裁切按含出血尺寸要求原稿，镜像与纯色补边按成品尺寸给出参考。达到阈值为 PASS，达到 75% 但未达阈值为 WARN，更低为 FAIL。长宽比偏差超过 2% 至少标为 WARN。严格模式拦截 WARN 和 FAIL。
- 切换出血方式会自动重新预检。1200 × 900 px 的稿件印成 100 × 75 mm、单边出血 3 mm，镜像延伸为 304.80 DPI。满出血裁切后嵌入 1178 × 900 px，铺满 106 × 81 mm，最低有效 DPI 为 282.22，精印门禁标为 WARN。
- 镜像延伸翻转边缘，满出血裁切等比铺满后居中取景，纯色底边保留完整原图并补边。安全区为提示叠线。实际出片使用 RGB 位图，色彩模式提示供印厂复核，不自动转 CMYK。
- 最长成品边不超过 5080 mm 时为 1:1，超过时依次采用 1:10、1:20、1:50、1:100。6000 × 3000 mm 原稿缩至纸面 600 × 300 mm，每边 5 mm 出血相应缩至 0.5 mm。铭牌区纸面宽 14 mm，裁切线 0.25 pt。页面框实测时按比例还原成品，核对误差上限 0.1 mm。
- 默认模板 `{material_code}_{safe_name}_{w}x{h}mm_bleed{b}mm_{material}.pdf`。另可插入 `{scale}`、`{seq}`、`{batch}`。必须保留编号与 .pdf 后缀，路径分隔符和危险字符会被清洗或拒绝，同批重名追加序号。

## 隐私与测试

离线策略要求只使用回环服务，前端无 CDN 和远程字体，CSP 限制页面连接到同源。界面明确标注策略声明，不采集网络请求或拦截次数。本机作业目录为 `var/uploads`、`var/datasets`、`var/exports`、`var/tmp`。确认清空后重新统计文件、字节及 `verified_zero`，旧链接失效。规则、匿名计数、内置样例以及用户已下载的副本仍保留。

pytest -q 实测 158 项通过 · 镜像样例 10/10 通过 · 8 张高清截图（3200 × 2000）。测试另有 1 条 Starlette TestClient 使用 httpx 的弃用提示。

**仅在可清空的演示环境使用冒烟和演示脚本。** 两者会清除该服务已有作业和上传，自动化中会修改材质设置并在结束时还原。后端测试使用项目本地 Python，浏览器冒烟需先启动服务。演示脚本也可自行启动，复用已运行的服务时不会将其关闭。

```sh
PYTHONPATH="$HOME/.local/opt/hackathon-tools/venvs/markitdown/lib/python3.12/site-packages" .venv/bin/python3 -B -m pytest -q
node --check frontend/app.js
node scripts/make_one_pager.mjs
node scripts/smoke_e2e.mjs
DEMO_FALLBACK=1 ./scripts/demo_5min.sh
./scripts/pack_public.sh
```

后端完整测试需要 pytest、httpx、pdfminer 和 PDFium。若测试依赖位置不同，将上述测试子进程的 PYTHONPATH 指向已有的相应库目录。浏览器冒烟保持 offline 模式，拦截全部请求，仅转发到真实的 127.0.0.1:8729 服务。任何外域请求或断言失败均返回非零退出码。降级时查看本地样例、截图和说明，失败状态仍保留。打包脚本只选取源代码、测试和列明的交付材料，扫描路径、凭据与外部链接后输出到 `/tmp/pub-ceo-order29/SAIG_29_公开交付包.zip`。

## REST API

JSON 使用 UTF-8，上传使用 multipart/form-data。出错时读取 `error.code`、`error.message` 与 `error.details`。下表 A 表示本机服务，B 表示浏览器和交付脚本。

| # | Method & Path | 说明 | Owner |
|---|---|---|---|
| 1 | `GET /api/health` | 健康检查：版本、离线状态、字体是否可用、var 目录可写、Python/引擎版本 | A 实现 / B 调用 |
| 2 | `GET /api/settings` | 读取当前设置（三档阈值/出血/命名模板/严格模式/比例策略/底色） | A / B |
| 3 | `PUT /api/settings` | 更新设置（部分字段），返回更新后完整设置；非法 → `E_SETTINGS_INVALID` | A / B |
| 4 | `GET /api/tiers` | 返回三档档位定义与当前阈值（可合并进 settings，但保留） | A / B |
| 5 | `POST /api/datasets/import` | `multipart/form-data`：`file`（.xlsx/.csv/.json）+ 可选 `format_hint=auto|#26|#27|generic`；解析尺寸表，落 `var/datasets/{dataset_id}.json`，返回 dataset | A / B |
| 6 | `GET /api/datasets` | 列出已导入数据集（摘要） | A / B |
| 7 | `GET /api/datasets/{dataset_id}` | 读取完整数据集（items 含校验 warnings） | A / B |
| 8 | `DELETE /api/datasets/{dataset_id}` | 删除数据集 | A / B |
| 9 | `POST /api/datasets/{dataset_id}/designs` | `multipart/form-data`：`material_code` + `file`（设计稿）或 `files[]` + `material_codes[]` 批量（同序）；或 `source=builtin` 选用 `deliverables/samples/` 内置稿（`sample_key`）；落 `var/uploads/{dataset_id}/{material_code}/original.<ext>` | A / B |
| 10 | `POST /api/designs/upload` | 无数据集直传：`multipart` `file` + `width_mm` `height_mm` `name` `material_code` 等表单字段，创建临时单物料数据集并返回 `dataset_id` + `item` | A / B |
| 11 | `GET /api/samples/designs` | 列出内置 10 张设计稿 + 低分测试稿（keys、建议文件名、像素、适用 material_code） | A / B |
| 12 | `GET /api/samples/designs/{sample_key}/file` | 返回内置示例 PNG | A / B |
| 13 | `GET /api/samples/tables` | 列出内置 2 份尺寸表（名称、文件、item 数） | A / B |
| 14 | `POST /api/qc/preview` | 预检按单项、请求、全局默认的优先级选择 `bleed_mode`，返回原稿 DPI、最终像素、有效 DPI、评级、最低像素、长宽比和安全区，不落盘 PDF | A / B |
| 15 | `POST /api/jobs` | 创建并同步执行（默认同步；小批量 ≤20 项；若无设计稿且 `use_builtin_samples=true` 则自动匹配内置稿）生成 PDF + 质检报告，返回 job 完整结果 | A / B |
| 16 | `GET /api/jobs` | 列出作业摘要 | A / B |
| 17 | `GET /api/jobs/{job_id}` | 作业详情：items[]、settings 快照、汇总统计 | A / B |
| 18 | `GET /api/jobs/{job_id}/items/{material_code}/pdf` | 单文件下载 `application/pdf`，`Content-Disposition: attachment; filename*=UTF-8''<urlencoded>`（无绝对路径） | A / B |
| 19 | `GET /api/jobs/{job_id}/items/{material_code}/preview.png` | 该 PDF 首页由后端渲染出的 PNG（供前端叠线放大镜；见 §3.5 说明） | A / B |
| 20 | `GET /api/jobs/{job_id}/bundle.zip` | 成品 ZIP（PDF+质检明细 xlsx/csv+manifest.json） | A / B |
| 21 | `GET /api/jobs/{job_id}/report.xlsx` / `report.csv` | 单独下载印前质检明细 | A / B |
| 22 | `GET /api/jobs/{job_id}/verify` | 回读核对页面框、Artwork 像素和 cm 矩阵、有效 DPI 与评级、文字、元数据、命名，返回 `{all_passed, items[]}` | A / B |
| 23 | `GET /api/privacy/status` | `network_policy_mode=loopback_csp_enforced` 为策略声明，`network_metrics_available=false`，`outbound_requests` 仅为兼容值。文件数、字节和清零核验次数取本机实测 | A / B |
| 24 | `POST /api/privacy/purge` | 物理清空 `var/uploads`、`var/exports`、`var/tmp`、`var/datasets`（保留 `var/settings.json` 与允许保留内置缓存；传 `keep_settings=true` 默认），删后复核目录为空，返回 `{purged_files, purged_bytes, verified_zero:true, targets[]}`；核验失败 `E_PURGE_VERIFY_FAILED` | A / B |
| 25 | `GET /api/audit/stats` | 运行统计：累计作业数、成功率、DPI 分布、清除次数（脱敏，无文件名路径） | A / B |
| 26 | `GET /`、`GET /static/*` | 提供 `frontend/` 静态页面与资源（`index.html`、`app.js`、`style.css`） | A(托管) / B(内容) |

## 截图索引

- [01　工作台导入尺寸表](deliverables/screenshots/01_工作台导入尺寸表.png)
- [02　物料清单与设计稿匹配_低分拦截](deliverables/screenshots/02_物料清单与设计稿匹配_低分拦截.png)
- [03　一键出片结果与质检汇总](deliverables/screenshots/03_一键出片结果与质检汇总.png)
- [04　真实PDF叠线放大镜检视_1比10主背景板](deliverables/screenshots/04_真实PDF叠线放大镜检视_1比10主背景板.png)
- [05　带警示放行输出对比](deliverables/screenshots/05_带警示放行输出对比.png)
- [06　材质档位与命名规则后台](deliverables/screenshots/06_材质档位与命名规则后台.png)
- [07　隐私与本地隔离中心](deliverables/screenshots/07_隐私与本地隔离中心.png)
- [08　清空清零核验完成](deliverables/screenshots/08_清空清零核验完成.png)
