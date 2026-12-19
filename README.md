# SAIG #29 · 设计稿一键出印刷文件

> **发单方**：江岸区蜂鸟创意 ｜ **验收导师席**：T05 活动与空间布置（B 级 · 60 分） ｜ **参赛选手**：11 号
> **验收成绩**：**T05 现场验收 80 分（二档 0.8 系数，T05 四单 300 分全清台）** ｜ 自动化测试 **160/160 全绿** ｜ 10 份印刷成品 PDF **10/10 回读 PASS**
> **隐私红线**：全链路本机回环离线运行，前端无 CDN 与远程字体、严格同源 CSP，隐私中心支持一键清空作业文件并核验 `verified_zero`。

[公网 HTTPS 在线演示](https://print.wcy0926lzy.com) · [一页说明 PDF](deliverables/SAIG_29_一页交付说明.pdf) · [五分钟演示稿](deliverables/DEMO_SCRIPT_5MIN.md) · [示例稿总览](deliverables/samples/preview_contact_sheet.png) · [十份印刷样例](deliverables/sample_pdfs/) · [版本记录 CHANGELOG](CHANGELOG.md) · [Releases 下载](https://github.com/jiuxiao1999-netizen/saig-29-print-export/releases)

---

## 一、核心界面预览

| 印前工作台导入尺寸表与实时画布 | 物料配稿与低分 DPI 严格门禁拦截 |
| :---: | :---: |
| ![工作台导入](deliverables/screenshots/01_工作台导入尺寸表.png) | ![低分门禁拦截](deliverables/screenshots/02_物料清单与设计稿匹配_低分拦截.png) |
| **一键批量出片与质检汇总** | **真实 PDF 叠线与 3.5× 放大镜检视（1:10 主背景板）** |
| ![批量出片结果](deliverables/screenshots/03_一键出片结果与质检汇总.png) | ![PDF叠线放大镜](deliverables/screenshots/04_真实PDF叠线放大镜检视_1比10主背景板.png) |

更多截图：[05 带警示放行对比](deliverables/screenshots/05_带警示放行输出对比.png) · [06 材质档位与命名规则后台](deliverables/screenshots/06_材质档位与命名规则后台.png) · [07 隐私与本地隔离中心](deliverables/screenshots/07_隐私与本地隔离中心.png) · [08 清空清零核验完成](deliverables/screenshots/08_清空清零核验完成.png)

---

## 二、公网 HTTPS 在线演示与本地启动

### 方式 1：公网 HTTPS 在线演示（免安装直接出片）
- **印前工作台**：**https://print.wcy0926lzy.com/#/workbench**
- **规则后台 / 隐私中心**：**https://print.wcy0926lzy.com/#/settings** · **https://print.wcy0926lzy.com/#/privacy**

### 方式 2：本机一键启动与入口

离线启动需 Python 3.12（FastAPI、uvicorn、Pillow、xlsxwriter）及系统中文字体（如 macOS STHeiti / Hiragino Sans GB），前端采用原生 HTML/CSS/JS 无需构建：

```bash
git clone https://github.com/jiuxiao1999-netizen/saig-29-print-export.git
cd saig-29-print-export
export PRINTPREP_SHARED_VENV="$HOME/printprep-python" # 已有项目内 .venv 时可省略
./scripts/setup_offline.sh && ./scripts/run.sh
```

- **印前工作台**：`http://127.0.0.1:8729/#/workbench`
- **规则后台**：`http://127.0.0.1:8729/#/settings`（三档 DPI 阈值、默认出血、文件名模板、严格门禁开关）
- **隐私中心**：`http://127.0.0.1:8729/#/privacy`（查看作业计数并执行物理清空核验）

---

## 三、核心能力与印前规则

- **原生兼容 `#26` / `#27` 尺寸表**：直接导入 `#26 物料清单`、`#27 活动报价单` 或通用 `.xlsx/.csv/.json` 尺寸表，精确保留小数毫米（如 `90.4 × 130.4 mm`）。
- **纯 Python 自研矢量印刷 PDF 引擎**：自动生成 TrimBox / BleedBox / MediaBox、0.25 pt 矢量裁切线、十字套准标、14 mm 中英文印前铭牌；最长边 >5080 mm 自动按 `1:10 / 1:20 / 1:50 / 1:100` 等比缩尺（如 6000×3000 mm 主舞台背景板 1:10 输出），实测最大成品尺寸误差 0.00016 mm。
- **有效 DPI 严格门禁与双模式出片**：按补出血后实际嵌入像素逐轴计算有效 DPI（默认精印 300 DPI / 室内写真 150 DPI / 大幅喷绘 72 DPI，支持镜像延伸、满出血裁切、纯色补边三种出血策略）；严格模式自动拦截 WARN/FAIL，放行模式带警示输出并独立回读核验。
- **实时印前预览画布与 3.5× 放大镜（v1.1.0）**：工作台内置实时印前预览画布、行级缩略图与尺寸/材质/出血原地微调标注；成品支持 Trim/Bleed/Media/Safe 四色叠线与 3.5× 放大镜逐角验片。
- **打包交付**：一键下载 ZIP（含成品 PDF、`印前质检明细.xlsx`、`印前质检明细.csv`、`manifest.json`，不含上传原稿）。

---

## 四、项目目录结构

```text
saig-29-print-export/
├── backend/                # FastAPI 服务、纯 Python 矢量 PDF Writer、有效 DPI 门禁、回读校验与质检导出
├── frontend/               # 原生 HTML/CSS/JS 印前工作台、实时画布、放大镜叠线检视、/settings 与 /privacy
├── deliverables/
│   ├── SAIG_29_一页交付说明.pdf # 严格 1 页 A4 交付说明
│   ├── DEMO_SCRIPT_5MIN.md # 5 分钟路演演示稿
│   ├── samples/            # 10 套原创设计稿 + 低分测试稿 + 总览接触表
│   ├── sample_pdfs/        # 10 份预生成成品印刷 PDF（回读 10/10 PASS）
│   ├── tables/             # 兼容 #26/#27 物料表、峰会标准 10 项与巴公房子户外示例表
│   └── screenshots/        # 8 张 3200×2000 高清截图
├── scripts/                # setup_offline.sh / run.sh / 冒烟与打包校验脚本
├── tests/                  # 自动化单元测试与独立回读测试（pytest）
├── CHANGELOG.md            # 版本变更记录
└── README.md               # 项目总说明
```

---

## 五、AI 协作研发说明（模型分工与占比）

### 1. 研发制作阶段模型分工（按工程产出工作量估算）

| 协作角色 / 模型 | 主要负责内容 | 估算占比 |
| :--- | :--- | :---: |
| **Codex（GPT-6.3-Astra）** | 自研矢量 PDF 引擎、DPI 门禁与回读核验、10 套原创设计稿与 10 份成品 PDF、印前工坊与实时预览画布、160 项单测、独立黑盒严审及定向整改 | **76%** |
| **Claude（Claude Opus 5.5）** | 只读总架构规划与双 Worker 零冲突接口契约（锁定印刷几何框精度、DPI 门禁与 `#26/#27` 尺寸表兼容标准） | **12%** |
| **Antigravity（Gemini 4）** | 多 Agent 并发编排、质量验收收口与 GitHub 规范化发布管理 | **7%** |
| **人工（11 号选手）** | 印前实操体验需求（实时预览画布与原地标注微调）、现场 T05 验收演示与拍板 | **5%** |

> 注：以上占比按各阶段实际交付任务与工程工作量估算，总计 100%。

### 2. 系统运行时模型依赖

- **0% 云端大模型（100% 纯本地离线印前引擎）**：全部尺寸解析、出血扩展、矢量 PDF 渲染与回读核验均在本机完成，无任何外域请求。


### 3. 模型与核心组件官方来源及引用链接

| 模型 / 组件 | 角色 | 官方来源与文档链接 |
| :--- | :--- | :--- |
| **OpenAI Codex** | 研发阶段自研矢量 PDF 引擎、实时画布与严审整改 | https://openai.com/codex/ |
| **Anthropic Claude** | 研发阶段总架构规划与双 Worker 零冲突接口契约 | https://www.anthropic.com/claude |
| **Google Gemini / Antigravity** | 研发阶段多 Agent 编排与交付规范治理 | https://ai.google.dev/gemini-api/docs |
| **FastAPI** | 后端 26 接口 REST 服务框架 | https://fastapi.tiangolo.com/ |
| **Pillow** | 图像重采样、出血延伸与像素密度预检 | https://python-pillow.org/ |
| **pdfminer.six / pypdfium2** | 成品印刷 PDF 独立回读解析与首页渲染预览 | https://github.com/pypdfium2-team/pypdfium2 |
| **XlsxWriter** | 印前质检明细 Excel 报表导出 | https://xlsxwriter.readthedocs.io/ |
---

## 六、复现测试与 Git 版本管理

```bash
# 运行后端单元测试与前端语法检查
.venv/bin/python3 -B -m pytest -q
node --check frontend/app.js

# 浏览器离线冒烟与脱敏打包
node scripts/smoke_e2e.mjs
./scripts/pack_public.sh
```

- 本仓库采用标准 `main` 主干 + SemVer 标签（`v1.0.0` → `v1.1.0`）+ GitHub Releases 管理，完整迭代记录见 [CHANGELOG.md](CHANGELOG.md)。
