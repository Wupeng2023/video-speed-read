---
name: video-speed-read
agent_created: true
description: 给一个视频链接（B站 / 抖音 / 小红书），提取字幕和元数据，生成带视频名片、可点击时间戳、数据图表（在位甘特图/传承图/条形图/密度曲线）、30 秒速读的单文件 HTML 速读报告。支持历史叙事型、清单分享型、通用型三种版式。当用户要求"速读这个视频""拆解这个视频""视频讲了什么""视频笔记""这个视频的要点"时使用。只做有字幕的视频，无字幕直接报错退出，不做本地视频上传、音轨下载或语音识别。
metadata:
  author: WorkBuddy
  version: 0.2.2
  icon: icon.png
---

# Video Speed Read（视频速读）

把视频拆成零基础读者能快速读懂的结构化报告：视频名片 + 可点击时间戳 + 真实数据图表 + 分节叙事。三平台统一流程，三种版式按内容选。

## 平台与字幕来源

| 平台 | 取字幕方式 | 成本 | 配置 |
|---|---|---|---|
| **B站** | 官方 API，脚本 `video_extract.py` | 免费 | 需 `BILI_SESSDATA`（字幕接口必须登录） |
| **抖音** | DataXAPI，脚本 `dataxapi_extract.py` | 约 $0.002 起 + AI 识别 $0.0038/分钟 | 需 `DATAXAPI_API_KEY` |
| **小红书** | DataXAPI，`--platform xiaohongshu` | 约 $0.02/次 | 同上 |

- **只做有字幕的**：拿不到字幕直接报错退出，不做音轨下载、不做本地上传、不做语音识别。
- DataXAPI 的返回里 `subtitle_source=speech_recognition` 表示 AI 转写（不是平台字幕）。默认接受，但报告里必须标明；要严守"只做平台字幕"可用 `--only-platform-subtitle`（会让多数口播视频被跳过）。
- 详细接入与计费见 `references/dataxapi.md`。

## 前置配置（一次性）

```bash
# B站：浏览器登录 bilibili.com → F12 → Application → Cookies → 复制 SESSDATA
export BILI_SESSDATA="你的SESSDATA"

# DataXAPI（抖音/小红书）：注册 https://dataxapi.com 后建 Key
export DATAXAPI_API_KEY="dx_你的Key"
```

Key 和 Cookie 只走环境变量，**绝不写进代码、报告或提交到仓库**。

## 工作流程

### 1. 固定目录 + 取素材

每个视频一个独立目录，命名 `output/<平台>-<视频ID>-<YYYYMMDD>/`。视频 ID 取素材包的 `post_id`（抖音/小红书）或 `bvid`（B站），取不到写 `unknown`。**所有中间产物和成品都放这个目录，不要散落到 output/ 根目录，也不要覆盖已有目录。**

```bash
# 先落临时文件，读出平台/ID 后规整到固定目录
mkdir -p output
python scripts/dataxapi_extract.py "完整分享口令或链接" > output/_pack.tmp.json
read PLATFORM VIDEO_ID <<< $(python -c "import json;d=json.load(open('output/_pack.tmp.json',encoding='utf-8'));print(d.get('platform') or 'bilibili', d.get('post_id') or d.get('bvid') or 'unknown')")
OUT="output/${PLATFORM}-${VIDEO_ID}-$(date +%Y%m%d)"
mkdir -p "$OUT" && mv output/_pack.tmp.json "$OUT/pack.json"
```

B站把取素材命令换成 `python scripts/video_extract.py "链接" --shots > output/_pack.tmp.json`，其余相同；小红书加 `--platform xiaohongshu`。抖音/小红书走 DataXAPI 会扣费。

目录内固定三件套：

```
output/<平台>-<视频ID>-<日期>/
  pack.json      # 原始素材，重做报告的唯一依据
  result.json    # 组装好的报告数据
  report.html    # 成品
```

输出统一素材包：字幕逐句带 `start/end`、标题、作者、链接、时长、封面 URL（B站有，抖音 transcript 可能为空）、指标。**无字幕会报错退出，此时如实告知用户，不要硬做报告。**

### 2. 重复分析先查目录（不要重复扣费）

**动手前先在 `output/` 下找这个视频已有的目录**（按平台 + 标题，或用上次对话里记下的路径），**不要先跑第 1 步**——第 1 步会调 DataXAPI 扣费，而目录名要取完素材才知道 ID，没法提前算出来。

找到目录后：

- 有 `result.json` → 直接跳到第 4 步渲染，**不要再调用 DataXAPI**；
- 只有 `pack.json` → 读它重新组装 `result.json`，同样零调用；
- 只有 `report.html` → 尽量从上面两种重做；
- 找不到目录 → 回到第 1 步取素材。

**只有用户明确要求"重新抓取最新字幕 / 换平台字幕语言"时才重跑 DataXAPI。** 不要因为换个版式、改个标题就重跑。

### 3. 选版式、组装 result.json

读 `$OUT/pack.json`，按 `templates/result.json` 与 `references/result-schema.md` 组装，写到 `$OUT/result.json`。字幕数组只能放 `subtitle`；首屏一句话副标题放 `hero_sub`；章节前的 KPI 放 `header_blocks`。版式选择：

| 版式 | 适用 | 典型内容块 |
|---|---|---|
| `history` | 按时间讲多个人物/朝代/阶段 | `grid` 并排甘特图 `gantt` + 条形图 `bars`，再加传承图 `succession` + 事件标记 + 密度曲线 `density` |
| `list` | 推荐多个并列条目并给出用法 | 工作流 `steps` + 深度卡 `sites`（是什么/好在哪/怎么用） |
| `general` | 演讲、教程、访谈 | `structure` + `ideas` + `timeline` + `quotes` + `mindmap` |

完整样例：`examples/demo_history.json`、`demo_list.json`、`demo_general.json`。

### 4. 渲染

```bash
python scripts/render_report.py "$OUT/result.json" -o "$OUT/report.html"
```

数据驱动单文件 HTML，纯 CSS/SVG 图表无外部库；时间戳自动变 `?t=秒数` 跳转链接；图片外链带 `no-referrer` 策略。

### 5. 交付

用 present_files 打开 `$OUT/report.html`，同时给 30 秒速读版和一句话结论。说明字幕类型：平台字幕 / AI 转写（AI 转写提醒专名可能有误）。

## 数据图表怎么用（真实数据，不编造）

- **时间轨道 `rail`**：`items:[{year,name,sec,event}]` 把年份/人物排成一条可点击的时间线，用于历史叙事的开篇。
- **人物本纪卡 `emperors`**：`items:[{name,title,years,sec,desc,tags,fall}]` 按序编号，`fall:true` 标红末代；`desc` 与 `tags` 必须来自字幕。
- **关键事件 `events`**：`items:[{sec,title,desc}]` 按时间顺序列出，点击跳视频。注意与 `gantt` 内部打点字段 `events:[{owner,year,label,sec}]` 结构不同。
- **在位甘特图 `gantt`**：横轴公元年份，`rows` 给每人的起止年与 `sec`，`events` 按 `owner`（行索引）+ `year` 打点，点标记跳视频对应秒数。
- **传承图 `succession`**：`nodes` 按顺序列出，`fall:true` 标红末代；`title` / `note` 会渲染成图上方的标题和说明。
- **条形图 `bars`**：`items[].value` 必须来自字幕统计（如段落字数），`sec` 给跳转点。
- **密度曲线 `density`**：默认按顶层 `subtitle` 每 10 秒的句数绘制；历史版可用 `bounds`（秒边界）+ `labels` + `fall_from` + `note` 改成按人物段落统计，还原北宋样张里的「叙事密度（按皇帝段落句数）」。
- **清单深度卡 `sites`**：每条展开 `detail`（是什么/好在哪/怎么用）+ `nums` 关键数字，全部来自字幕。

## 质量红线（必须遵守）

- **不臆造**：人物、数字、引文、时间点都要能在字幕里找到；找不到留空或写"字幕未提及"。
- **时间点必须真实**：`t`/`when`/`sec`/`start` 必须来自字幕 `start` 秒数，不能推算；渲染器会变成跳转链接，编造会跳错。
- **图表数据真实**：年份、字数、事件必须由字幕内容统计或字幕明确说出的年份得出。
- **URL 照抄**：封面、原视频链接只能来自素材包，拿不到留空，不拼接不猜测。
- **区分字幕类型**：AI 转写（`subtitle_kind: ai`）专名/数字错误率高，报告标注并尽量按标题简介校正。
- **口语转书面**：提炼时不要改变原意；`quotes` 必须是字幕原句。
- **面向零基础**：专有名词首次出现时半句解释；剧透内容标注【剧透】。
- **字幕不入正文**：完整字幕放 `fold` 折叠区，默认收起，不在报告主体大段展示。

## 图片从哪来

| 图片 | B站 | 抖音/小红书（DataXAPI transcript） |
|---|---|---|
| 封面 | `view` 接口 `data.pic`，免费 | 通常不返回，留空或另接 media 接口 |
| 作者头像 | `data.owner.face`，免费 | 通常不返回 |
| 关键帧 | `videoshot` 雪碧图 + 时间索引（`--shots`） | 无 |
| 视频内 PPT/图表 | 字幕里没有 | 同左 |

图片全是外链，不下载不存储；渲染器有全局 `no-referrer` 策略规避防盗链。

## 文件说明

- `scripts/video_extract.py`：B站链接 → 素材包（纯标准库）
- `scripts/dataxapi_extract.py`：抖音/小红书链接 → 素材包（走 DataXAPI）
- `scripts/render_report.py`：result.json → 单文件 HTML（数据驱动，三种版式 + 图表）
- `templates/result.json`：报告 schema 骨架
- `references/result-schema.md`：字段说明与版式选择
- `references/dataxapi.md`：DataXAPI 接入、计费、踩坑
- `references/style.md`：写作口吻与避坑
- `examples/`：三种版式的完整可运行样例

依赖：Python 3.9+，仅标准库；无需安装第三方包。

## 快速开始

```bash
export BILI_SESSDATA="你的SESSDATA"
export DATAXAPI_API_KEY="dx_你的Key"

# 每个视频固定一个目录（ID 取素材包 post_id / bvid）
python scripts/dataxapi_extract.py "抖音分享口令" > output/_pack.tmp.json
read PLATFORM VIDEO_ID <<< $(python -c "import json;d=json.load(open('output/_pack.tmp.json',encoding='utf-8'));print(d.get('platform') or 'bilibili', d.get('post_id') or d.get('bvid') or 'unknown')")
OUT="output/${PLATFORM}-${VIDEO_ID}-$(date +%Y%m%d)"
mkdir -p "$OUT" && mv output/_pack.tmp.json "$OUT/pack.json"

# 重复分析：先在 output/ 找到该视频已有目录，若其中有 result.json，跳过上面取素材，直接渲染
# 读 $OUT/pack.json，按 templates/result.json 产出 $OUT/result.json（选版式）
python scripts/render_report.py "$OUT/result.json" -o "$OUT/report.html"
```

离线自测（无网络、无 Cookie）：
```bash
python scripts/render_report.py examples/demo_history.json -o /tmp/h.html
python scripts/render_report.py examples/demo_list.json -o /tmp/l.html
python scripts/render_report.py examples/demo_general.json -o /tmp/g.html
```
