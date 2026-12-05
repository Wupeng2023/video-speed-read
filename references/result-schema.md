# result.json 结构说明

宿主 Agent 读完素材包（`video_extract.py` / `dataxapi_extract.py` 的输出）后，按此结构产出 `result.json`，再用 `render_report.py` 渲染成单文件 HTML。

## 顶层字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `layout` | 是 | `general` / `history` / `list`，决定版式基调；实际由 `sections[].blocks[].type` 决定内容 |
| `title` | 是 | 视频标题，照抄素材包 |
| `subtitle` | 否 | 一句话副标题 |
| `mark` | 否 | Hero 背景大字，1–4 字，如「宋」「AI」 |
| `badge` / `badge_sub` | 否 | Hero 左侧徽标两行文字 |
| `url` | 是 | 原视频链接，照抄素材包，绝不生成 |
| `source_note` | 否 | 数据源与字幕类型说明 |
| `footer` | 否 | 页脚说明 |
| `card` | 否 | `cover_url`（照抄）+ `meta` 数组（平台/作者/时长等字符串） |
| `sections` | 是 | 章节数组，见下 |
| `subtitle` | 否 | 字幕数组 `[{start,end,text}]`，用于折叠区与密度图 |

## 章节与内容块

每个 section：`{nav, title, sub?, blocks:[]}`。`nav` 是顶部导航短名。

`blocks[].type` 支持：

| type | 用途 | 关键字段 |
|---|---|---|
| `text` | 概览段落 | `text` |
| `kpi` | 指标卡 | `items:[{n,l}]` |
| `structure` | 结构大纲表 | `items:[{t,title,summary}]` |
| `ideas` | 核心观点 | `items:[{t,title,evidence,interpretation}]` |
| `timeline` | 时间线表 | `items:[{when,event}]` |
| `rail` | 时间轨道（年份/人物排成一条线） | `cap`, `items:[{year,name,sec,event}]` |
| `emperors` | 人物本纪卡（按序编号，末代标红） | `items:[{name,title,years,sec,desc,tags:[],fall}]` |
| `events` | 关键事件表 | `items:[{sec,title,desc}]` |
| `quotes` | 金句 | `title`, `items:[{text,t}]` |
| `mindmap` | 内容地图 | `items:[{title,items:[]}]` |
| `bars` | 条形图 | `title,unit,cap,note,items:[{name,value,sec,fall}]` |
| `gantt` | 在位甘特图 | `ymin,ymax,ticks,note,rows:[{name,y0,y1,years,sec,fall}],events:[{owner,year,label,sec}]` |
| `succession` | 传承脉络图 | `nodes:[{name,sub,sec,fall}]` |
| `density` | 叙事密度曲线 | `title`；数据自动取自顶层 `subtitle` |
| `steps` | 工作流卡片 | `items:[{name,sub,hint}]` |
| `sites` | 深度清单卡 | `items:[{name,em,role,color,detail:{},nums:[]}]` |
| `fold` | 折叠逐句字幕 | 无；数据自动取自顶层 `subtitle` |

## 三条硬规则

1. **时间点必须真实**：所有 `t` / `when` / `sec` / `start` 必须来自素材包字幕的 `start` 秒数，不能推算。渲染器会把它们变成 `?t=秒数` 跳转链接。
2. **URL 照抄**：`url`、`cover_url` 只能来自素材包；拿不到就留空，绝不拼接或猜测。
3. **图表数据真实**：`bars` 的 value、`gantt` 的年份、`events` 的年份必须由字幕内容统计或字幕明确说出的年份得出，不能编造。`events[].owner` 是该事件归属的行索引（从 0 开始），用于避免边界年份重复打点。

## 版式怎么选

- **history（历史叙事型）**：视频按时间顺序讲多个人物/朝代/阶段。推荐 7 节：`text`+`kpi` 概览 → `rail` 时间轨道 → `emperors` 本纪卡 → `events` 关键事件 → `gantt`+`bars`+`succession` 数据图表 → `density`+`quotes` 脉络 → `fold` 全字幕。完整骨架见 `examples/demo_history.json`。注意 `gantt` 内的事件打点字段叫 `events`，与本节的 `events` 块同名但结构不同（前者 `{owner,year,label,sec}`，后者 `{sec,title,desc}`）。
- **list（清单分享型）**：视频推荐多个并列条目且给出用法。用 `steps` + `sites` 深度卡，每条展开「是什么/好在哪/怎么用」。
- **general（通用型）**：演讲、教程、访谈等。用 `text` + `structure` + `ideas` + `timeline` + `quotes` + `mindmap`。

完整可运行样例见 `examples/demo_history.json`、`demo_list.json`、`demo_general.json`。
