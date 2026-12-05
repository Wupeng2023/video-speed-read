<div align="center">

<img src="icon.png" width="112" alt="video-speed-read">

# video-speed-read

**一个视频链接，变成一份可交互的速读报告。**

给一个 B站 / 抖音 / 小红书链接，自动提取字幕与元数据，生成单文件 HTML：视频名片、可点击时间戳、真实数据图表、30 秒速读、分节叙事。没看过视频的人也能快速读懂内容。

![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue)
![License MIT](https://img.shields.io/badge/license-MIT-green)
![Platforms](https://img.shields.io/badge/platforms-Bilibili%20%7C%20Douyin%20%7C%20Xiaohongshu-lightgrey)
[![Version](https://img.shields.io/github/v/release/Wupeng2023/video-speed-read?label=version)](https://github.com/Wupeng2023/video-speed-read/releases/latest)

> 接受平台字幕与 AI 转写字幕（须标注来源），两者都没有才报错退出；不下载视频、不做音轨下载或本地语音识别。

</div>

## 目录

- [效果预览](#效果预览)
- [支持的平台](#支持的平台)
- [安装与配置](#安装与配置)
- [用法](#用法)
- [三种版式怎么选](#三种版式怎么选)
- [目录结构](#目录结构)
- [数据与隐私](#数据与隐私)
- [质量红线](#质量红线)
- [GitHub 仓库](#github-仓库)
- [License](#license)

## 效果预览

报告按内容类型选版式，三种示例可直接渲染：

| 版式 | 适用 | 核心图表 | 示例数据 |
|---|---|---|---|
| 历史叙事型 | 按时间讲多个人物/朝代/阶段 | 在位甘特图（带事件标记）、传承脉络图、叙事密度曲线 | `examples/demo_history.json` |
| 清单分享型 | 推荐多个并列条目并给出用法 | 四步工作流、深度卡片（是什么/好在哪/怎么用） | `examples/demo_list.json` |
| 通用型 | 演讲、教程、访谈等 | 结构大纲、核心观点、时间线、金句、内容地图 | `examples/demo_general.json` |

```bash
python scripts/render_report.py examples/demo_history.json -o demo.html
```

数据驱动单文件 HTML，纯 CSS/SVG 图表无外部库；所有时间点可点击跳回原视频对应秒数。

## 支持的平台

| 平台 | 字幕来源 | 成本 | 需要的配置 |
|---|---|---|---|
| **B站** | 官方字幕 API | 免费 | `BILI_SESSDATA`（字幕接口必须登录） |
| **抖音** | [DataXAPI](https://dataxapi.com) `douyin.videos.transcript.get` | 约 $0.002/次 + AI 识别 $0.0038/分钟 | `DATAXAPI_API_KEY` |
| **小红书** | DataXAPI `xiaohongshu.videos.transcript.get` | 约 $0.02/次 | 同上 |

B站只需一个 Cookie，成本为零。抖音/小红书的接口有签名校验，自己抓取不现实，因此走第三方数据 API；费用按实际调用产生，失败不扣费。

<details>
<summary>关于 DataXAPI（展开）</summary>

本 skill 在抖音/小红书链路上调用 DataXAPI 的字幕接口。它返回全文、逐句时间戳、SRT 和元数据，是报告里"可点击时间戳"和"数据图表"的数据来源。

- 注册（邮箱即可，不绑卡）：https://dataxapi.com
- 文档：https://dataxapi.com/zh/apis
- Key 只从环境变量 `DATAXAPI_API_KEY` 读取，**不会**写进代码、报告或日志
- 可用 `python scripts/dataxapi_extract.py "任意链接" --balance` 查余额（不扣费）
- `subtitle_source` 会标明是 `platform_subtitle`（平台字幕）还是 `speech_recognition`（AI 转写）；后者有识别误差，报告会标注

详见 `references/dataxapi.md`（含异步轮询、结果截断、图片限制等实测细节）。

</details>

## 安装与配置

```bash
git clone https://github.com/Wupeng2023/video-speed-read.git
cd video-speed-read
```

依赖：Python 3.9+，**仅标准库**，无需 pip install。作为 WorkBuddy skill 使用时，把整个目录放到 `~/.workbuddy/skills/video-speed-read/`。

配置环境变量：

```bash
# B站：浏览器登录 bilibili.com → F12 → Application → Cookies → 复制 SESSDATA
export BILI_SESSDATA="你的SESSDATA"

# DataXAPI（抖音/小红书）
export DATAXAPI_API_KEY="dx_你的Key"
```

Windows PowerShell：

```powershell
$env:BILI_SESSDATA="你的SESSDATA"
$env:DATAXAPI_API_KEY="dx_你的Key"
```

> **安全提醒**：Key 和 Cookie 只走环境变量，绝不写进代码或提交到仓库。`mcp.json` 等本机配置文件如果包含 Key，不要上传。

## 用法

### 方式一：在 WorkBuddy 里直接说

安装为 skill 后，直接给链接并说"速读这个视频"：

> 速读这个视频：https://v.douyin.com/xxxxx/

宿主 Agent 会自动完成取素材 → 选版式 → 组装 JSON → 渲染 → 打开报告。

### 方式二：命令行

```bash
# 1. 取素材包（--out 自动建 output/<平台>-<ID>-<日期>/ 并写入 pack.json）
python scripts/video_extract.py "B站链接" --shots --out
# 或
python scripts/dataxapi_extract.py "抖音完整分享口令" --out
# 或小红书
python scripts/dataxapi_extract.py "小红书链接" --platform xiaohongshu --out

# 默认根目录 E:\Workbuddy工作空间\video-speed-read\output，可用 --out-dir 改；
# stdout 打印 pack.json 绝对路径，把它记为 OUT。

# 2. 读 OUT/pack.json，按模板产出 OUT/result.json（选版式、填内容块）
#    参考 templates/result.json 与 references/result-schema.md

# 3. 渲染
python scripts/render_report.py "OUT/result.json" -o "OUT/report.html"
```

重复分析同一视频时，先看已有目录里的 `result.json` / `pack.json`，不要再调 API。完整工作流见 `SKILL.md`。

## 三种版式怎么选

图表数据必须来自字幕统计或字幕明确说出的年份，不编造。详见 `references/result-schema.md` 与 `references/style.md`。

<details>
<summary>内容块说明（展开）</summary>

- **时间轨道 `rail`**：把年份/人物排成一条可点击时间线
- **人物本纪卡 `emperors`**：按序编号，`fall:true` 标红末代
- **关键事件 `events`**：按时间顺序列出，点击跳视频
- **在位甘特图 `gantt`**：横轴公元年份，事件按 `owner`（行索引）+ `year` 打点
- **传承图 `succession`**：`nodes` 按顺序列出，`title` / `note` 渲染成标题和说明
- **条形图 `bars`**：`items[].value` 必须来自字幕统计
- **密度曲线 `density`**：默认按顶层 `subtitle` 每 10 秒句数；历史版可用 `bounds` + `labels` 按人物段落统计
- **清单深度卡 `sites`**：每条展开 `detail` + `nums` 关键数字，全部来自字幕

</details>

## 目录结构

<details>
<summary>展开查看</summary>

```text
video-speed-read/
├── SKILL.md                      # skill 主入口（WorkBuddy 读取）
├── README.md                     # 本文件
├── LICENSE                       # MIT
├── .gitignore                    # 排除 Key / Cookie / 缓存 / 临时数据
├── icon.png
├── scripts/
│   ├── video_extract.py          # B站链接 → 素材包（纯标准库）
│   ├── dataxapi_extract.py       # 抖音/小红书 → 素材包（DataXAPI）
│   └── render_report.py          # result.json → 单文件 HTML（三种版式 + 图表）
├── templates/
│   └── result.json               # 报告 schema 骨架
├── references/
│   ├── result-schema.md          # 字段说明与版式选择
│   ├── dataxapi.md               # DataXAPI 接入、计费、踩坑
│   └── style.md                  # 写作口吻与避坑
└── examples/
    ├── demo_history.json         # 历史叙事型完整样例
    ├── demo_list.json            # 清单分享型完整样例
    └── demo_general.json         # 通用型完整样例
```

</details>

## 数据与隐私

- 字幕内容会发送给 DataXAPI（抖音/小红书链路）或 B站官方接口（B站链路）。公开视频无妨；处理私有/敏感内容前请自行确认合规性。
- 报告是单文件 HTML，图片为外链（不下载、不存储），页面带 `no-referrer` 策略规避防盗链。
- 本 skill 不保存视频文件、不保存字幕到本地（除用户主动重定向输出的素材包）。

## 质量红线

- 不臆造人物、数字、引文、时间点；找不到就留空或写"字幕未提及"
- 时间点必须来自真实字幕秒数，不能推算
- 图表数据来自真实字幕统计
- URL 照抄素材包，不生成不猜测
- AI 转写字幕标注专名可能有误，并尽量按标题/简介校正
- 完整字幕收进折叠区，不在正文大段展示

## GitHub 仓库

已发布到公开仓库：**https://github.com/Wupeng2023/video-speed-read**

- 更新日志：[CHANGELOG.md](CHANGELOG.md)
- 版本发布：[Releases](https://github.com/Wupeng2023/video-speed-read/releases)
- 默认分支 `main`，本地分支 `master`；`origin` 指向 SSH 地址 `github-workbuddy:Wupeng2023/video-speed-read.git`

后续更新用一键脚本（在工作区目录执行），自动读取版本号、更新 CHANGELOG、打 tag 并创建 Release：

```bash
bash 提交材料/push_to_github.sh v0.3.0 "本次更新说明"
```

推送前检查无 Key / Cookie 泄漏（应无输出）：

```bash
grep -rE 'dx_[A-Za-z0-9]{16,}|SESSDATA=[A-Za-z0-9%]{16,}' . --exclude-dir=.git
```

## License

MIT
