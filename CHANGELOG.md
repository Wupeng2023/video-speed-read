# Changelog

本项目的所有重要变更都会记录在此文件中。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [0.3.0] - 2026-12-05

### Added
- `dataxapi_extract.py` / `video_extract.py` 支持 `--out` / `--out-dir`，固定每个视频的输出目录（`pack.json` / `result.json` / `report.html`），避免重复调用 DataXAPI 造成重复扣费
- 按需补封面：仅当 transcript 未返回 cover 时才调用 `douyin.videos.media.get`
- 报告渲染器恢复认可样张：在位甘特图、传承图、密度曲线等历史叙事图表
- DataXAPI 长结果 `read_more` 续读；异步轮询上限可用 `DATAXAPI_MAX_POLLS` 调整

### Changed
- 字幕口径明确：接受平台字幕与 AI 语音转写（`subtitle_source=speech_recognition`），两者都没有才报错退出；不下载视频、不做本地 ASR
- Windows PowerShell 配置与命令修正
- README 美化：居中 logo、徽章、目录锚点、折叠块

### Fixed
- 渲染器 f-string 引号、时间戳正则、重复卡片、三元组解包、甘特图事件边界重复等问题

## [0.2.0] - 2026-12-05

### Added
- B站 / 抖音 / 小红书三平台字幕提取链路
- 三种版式：历史叙事型 / 清单分享型 / 通用型
- 单文件 HTML 报告：视频名片、可点击时间戳、30 秒速读、分节叙事与数据图表

## [0.1.0] - 2026-12-05

### Added
- 初始版本，基于 `book-speed-read` 派生
