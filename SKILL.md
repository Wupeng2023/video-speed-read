---
name: video-speed-read
agent_created: true
description: 给一个视频链接（B站 / 抖音 / 小红书），提取字幕和元数据，生成带视频名片、可点击时间戳、数据图表（在位甘特图/传承图/条形图/密度曲线）、30 秒速读的单文件 HTML 速读报告。支持历史叙事型、清单分享型、通用型三种版式。当用户要求"速读这个视频""拆解这个视频""视频讲了什么""视频笔记""这个视频的要点"时使用。接受平台字幕与 AI 转写字幕（须标注来源），两者都没有才报错退出；不做本地视频上传、音轨下载或本地语音识别。
metadata:
  author: WorkBuddy
  version: 0.3.0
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

- **口径明确（重要）**：接受两种文字来源——① 平台自带字幕；② DataXAPI 返回的 AI 语音转写（`subtitle_source=speech_recognition`）。抖音口播类视频多数走 ②，这是**默认且正常**的路径，不必询问用户。只有两者都没有时才报错退出：**不下载视频、不做本地 ASR、不编造字幕**。
- 用 AI 转写时，报告页脚必须标注来源，且专名/数字要按标题、简介尽量校正（实测有误识，如「赵煦」被写成「赵顼」）。
- `--only-platform-subtitle` 是可选严格模式，会让多数抖音视频被跳过；普通任务**不要加**。若误加后报错，按下方「失败降级」处理。
- 详细接入与计费见 `references/dataxapi.md`。

## 前置配置（一次性）

**Windows PowerShell（本机默认环境）：**

```powershell
# B站：浏览器登录 bilibili.com → F12 → Application → Cookies → 复制 SESSDATA
$env:BILI_SESSDATA = "你的SESSDATA"

# DataXAPI（抖音/小红书）：注册 https://dataxapi.com 后建 Key
$env:DATAXAPI_API_KEY = "dx_你的Key"
```

**Git Bash / macOS / Linux：**

```bash
export BILI_SESSDATA="你的SESSDATA"
export DATAXAPI_API_KEY="dx_你的Key"
```

Key 和 Cookie 只走环境变量，**绝不写进代码、报告或提交到仓库**。
注：本机 `~/.workbuddy/mcp.json` 里虽有 DataXAPI 配置，但 MCP 连接器实测 401，脚本走原生 HTTP + Bearer，以环境变量为准。

## 工作流程

### 1. 固定目录 + 取素材（一行命令）

脚本的 `--out` 会自动按 `平台-视频ID-日期` 拼目录并写入 `pack.json`，stdout 打印目录绝对路径。**默认根目录固定为 `E:\Workbuddy工作空间\video-speed-read\output`**，从不同盘符/目录调用也不会散落。视频 ID 取素材包的 `post_id`（抖音/小红书）或 `bvid`（B站），取不到写 `unknown`。

Windows PowerShell / Git Bash / macOS / Linux **命令完全相同**（跨平台写法）：

```bash
# 抖音（直接粘完整分享口令）
python scripts/dataxapi_extract.py "完整分享口令或链接" --out

# 小红书
python scripts/dataxapi_extract.py "链接" --platform xiaohongshu --out

# B站（--shots 附带关键帧雪碧图）
python scripts/video_extract.py "B站链接" --shots --out
```

输出示例：`E:\Workbuddy工作空间\video-speed-read\output\douyin-7703620687252032777-20261205\pack.json`。把这条路径作为后续步骤的 `$OUT`。

自定义根目录用 `--out-dir "D:\your\path"`。抖音/小红书走 DataXAPI 会扣费；**transcript 没返回封面时脚本会自动补调 `douyin.videos.media.get`（$0.002/次）取封面**，已返回则不重复扣费。

目录内固定三件套：

```
output/<平台>-<视频ID>-<日期>/
  pack.json      # 原始素材，重做报告的唯一依据
  result.json    # 组装好的报告数据
  report.html    # 成品
```

输出统一素材包：字幕逐句带 `start/end`、标题、作者、链接、时长、封面 URL（B站有；抖音/小红书 transcript 为空时脚本已按需补调 media.get）、指标、字幕来源。**平台字幕和 AI 转写都没有时报错退出，此时如实告知用户，不要硬做报告、不要编造字幕。**

### 失败降级（遇到错误先按这里处理，不要停下来问用户）

| 报错 | 含义 | 自动降级动作 |
|---|---|---|
| `严格模式：本次来源为 ... AI 转写，已跳过` | 误加了 `--only-platform-subtitle`，抖音口播视频基本都会触发 | **去掉 `--only-platform-subtitle` 重跑**，接受 AI 转写并在报告标注来源 |
| `该视频既无平台字幕、也无 AI 转写结果` | 确实两种文字来源都没有 | 如实告知用户此视频无法速读，结束；**不要**下载视频或跑本地 ASR |
| `异步任务轮询超时` | 超长视频等待超限 | 用同一链接重跑（结果一般已缓存，不再扣费）；或设 `DATAXAPI_MAX_POLLS=120` 提高上限 |
| `DataXAPI HTTP 401` | Key 无效或环境变量没传 | 检查 `$env:DATAXAPI_API_KEY` 是否已设置；本机 mcp.json 的配置脚本不读 |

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
# 前置配置见上节；下面命令在 PowerShell / Git Bash / macOS / Linux 通用

# 1. 取素材（--out 自动落盘到固定目录，stdout 给出绝对路径）
python scripts/dataxapi_extract.py "抖音分享口令" --out
# 把输出的路径记为 OUT；重复分析前先检查该目录是否已有 result.json，有则跳过取素材

# 2. 读 OUT/pack.json，按 templates/result.json 产出 OUT/result.json（选版式）
# 3. 渲染
python scripts/render_report.py "OUT/result.json" -o "OUT/report.html"
```

> 上面 `OUT` 是占位符，实际使用时替换成第 1 步打印的绝对路径（如 `E:\Workbuddy工作空间\video-speed-read\output\douyin-7703620687252032777-20261205`）。

离线自测（无网络、无 Cookie），输出到当前目录的 `_test_*.html`：
```bash
python scripts/render_report.py examples/demo_history.json -o _test_h.html
python scripts/render_report.py examples/demo_list.json -o _test_l.html
python scripts/render_report.py examples/demo_general.json -o _test_g.html
```
