# Changelog

All notable changes to **SAIG #29 · 设计稿一键出印刷文件** are documented in this file.

## [v1.2.1] - 2026-12-19
### Fixed
- 修复 Linux `systemd ProtectHome=true` 沙箱环境下 `load_pdfium()` 访问不可读 `/home` 导致 `preview.png` 报 500 的问题：优先直接导入当前虚拟环境中的 `pypdfium2` 并捕获回退路径权限异常。

## [v1.2.0] - 2026-12-19
### Added
- **明暗主题切换**：新增浅色 / 深色主题一键切换按钮与 `localStorage` 偏好持久化，适配电脑端与手机端并严守页面 CSP 策略。
- **README 模型来源与引用链接**：补全研发阶段与运行阶段全部 AI 模型及核心开源组件的官方来源链接。

## [v1.1.1] - 2026-12-19
### Added
- 正式上线公网 HTTPS 二级域名 `https://print.wcy0926lzy.com`（支持工作台实时画布、3.5× 放大镜检视与直接出片）。
- 同步补齐 Linux 云端中文字体回退（WenQuanYi / Noto CJK）与 `PRINTPREP_ALLOWED_ORIGINS` 反代 Origin 白名单支持。

## [v1.1.0] - 2026-12-19
### Added & Fixed
- **实时印前预览画布升级**（`85e9848`）：新增实时印前预览画布、行级缩略图以及尺寸/材质/出血原地标注微调。
- **本机反代兼容热修**（`bd8f1a4`）：放行本机回环 `*.localhost` 代理 Origin，外域请求仍严格 400 拦截。
- **文档与版本管理规范化**：升级 `README.md`（嵌入 4 张核心截图、目录树导航与 AI 协作模型分工占比），新增 `CHANGELOG.md`，补齐 `v1.1.0` SemVer 标签与最新 Release 交付包。

## [v1.0.0] - 2026-12-18
### Added
- 初始完整交付版（`e542616`）：原生兼容 `#26/#27` 物料尺寸表、纯 Python 自研矢量印刷 PDF 引擎、有效 DPI 严格门禁与独立回读核验、10 份成品印刷 PDF、8 张 3200×2000 截图、1 页 A4 PDF 与离线隐私清零中心。
