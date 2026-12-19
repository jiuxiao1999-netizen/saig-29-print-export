# Changelog

All notable changes to **SAIG #29 · 设计稿一键出印刷文件** are documented in this file.

## [v1.1.0] - 2026-12-19
### Added & Fixed
- **实时印前预览画布升级**（`85e9848`）：新增实时印前预览画布、行级缩略图以及尺寸/材质/出血原地标注微调。
- **本机反代兼容热修**（`bd8f1a4`）：放行本机回环 `*.localhost` 代理 Origin，外域请求仍严格 400 拦截。
- **文档与版本管理规范化**：升级 `README.md`（嵌入 4 张核心截图、目录树导航与 AI 协作模型分工占比），新增 `CHANGELOG.md`，补齐 `v1.1.0` SemVer 标签与最新 Release 交付包。

## [v1.0.0] - 2026-12-18
### Added
- 初始完整交付版（`e542616`）：原生兼容 `#26/#27` 物料尺寸表、纯 Python 自研矢量印刷 PDF 引擎、有效 DPI 严格门禁与独立回读核验、10 份成品印刷 PDF、8 张 3200×2000 截图、1 页 A4 PDF 与离线隐私清零中心。
