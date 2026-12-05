# video-speed-read

把一个视频链接变成一份可交互的速读报告。给一个 B站 / 抖音 / 小红书链接，自动提取字幕与元数据，生成单文件 HTML：视频名片、可点击时间戳、真实数据图表、30 秒速读、分节叙事。没看过视频的人也能快速读懂内容。

**只做有字幕的视频**：拿不到字幕直接报错退出，不下载视频、不做音轨下载、不做本地语音识别。

## 效果预览

报告按内容类型选版式，三种示例可直接打开：

| 版式 | 适用 | 示例文件 |
|---|---|---|
| 历史叙事型 | 按时间讲多个人物/朝代/阶段 | `examples/demo_history.json` |
| 清单分享型 | 推荐多个并列条目并给出用法 | `examples/demo_list.json` |
| 通用型 | 演讲、教程、访谈 | `examples/demo_general.json` |

渲染命令：

```bash
python scripts/render_report.py examples/demo_history.json -o demo.html
```

## 支持的平台

| 平台 | 字幕来源 | 成本 | 需要的配置 |
|---|---|---|---|
| **B站** | 官方字幕 API | 免费 | `BILI_SESSDATA`（字幕接口必须登录） |
| **抖音** | [DataXAPI](https://dataxapi.com) `douyin.videos.transcript.get` | 约 $0.002/次 + AI 识别 $0.0038/分钟 | `DATAXAPI_API_KEY` |
| **小红书** | DataXAPI `xiaohongshu.videos.transcript.get` | 约 $0.02/次 | 同上 |

> B站只需一个 Cookie，成本为零。抖音/小红书的接口有签名校验，自己抓取不现实，因此走第三方数据 API；费用按实际调用产生，失败不扣费。

### 关于 DataXAPI

本 skill 在抖音/小红书链路上调用 DataXAPI 的字幕接口。它返回全文、逐句时间戳、SRT 和元数据，是报告里"可点击时间戳"和"数据图表"的数据来源。

- 注册（邮箱即可，不绑卡）：https://dataxapi.com
- 文档：https://dataxapi.com/zh/apis
- Key 只从环境变量 `DATAXAPI_API_KEY` 读取，**不会**写进代码、报告或日志
- 可用 `python scripts/dataxapi_extract.py "任意链接" --balance` 查余额（不扣费）
- `subtitle_source` 会标明是 `platform_subtitle`（平台字幕）还是 `speech_recognition`（AI 转写）；后者有识别误差，报告会标注

详见 `references/dataxapi.md`（含异步轮询、结果截断、图片限制等实测细节）。

## 安装

```bash
git clone <你的仓库地址> video-speed-read
cd video-speed-read
```

依赖：Python 3.9+，**仅标准库**，无需 pip install。作为 WorkBuddy skill 使用时，把整个目录放到 `~/.workbuddy/skills/video-speed-read/`。

## 配置

```bash
# B站：浏览器登录 bilibili.com → F12 → Application → Cookies → 复制 SESSDATA
export BILI_SESSDATA="你的SESSDATA"

# DataXAPI（抖音/小红书）
export DATAXAPI_API_KEY="dx_你的Key"
```

Windows PowerShell 对应写法：

```powershell
$env:BILI_SESSDATA="你的SESSDATA"
$env:DATAXAPI_API_KEY="dx_你的Key"
```

> **安全提醒**：Key 和 Cookie 只走环境变量，绝不写进代码或提交到仓库。`mcp.json` 等本机配置文件如果包含 Key，不要上传。

## 用法

### 方式一：在 WorkBuddy 里直接说

安装为 skill 后，直接给链接并说"速读这个视频"，例如：

> 速读这个视频：https://v.douyin.com/xxxxx/

宿主 Agent 会自动完成取素材 → 选版式 → 组装 JSON → 渲染 → 打开报告。

### 方式二：命令行

```bash
# 1. 取素材包
python scripts/video_extract.py "B站链接" --shots > pack.json
# 或
python scripts/dataxapi_extract.py "抖音完整分享口令" > pack.json

# 2. 读 pack.json，按模板产出 result.json（选版式、填内容块）
#    参考 templates/result.json 与 references/result-schema.md

# 3. 渲染
python scripts/render_report.py result.json -o report.html
```

## 三种版式怎么选

| 版式 | 内容特征 | 核心图表 |
|---|---|---|
| `history` | 按时间顺序讲多个人物/朝代/阶段 | 在位甘特图（带事件标记）、传承脉络图、叙事密度曲线 |
| `list` | 推荐多个并列条目并给出用法 | 四步工作流、深度卡片（是什么/好在哪/怎么用） |
| `general` | 演讲、教程、访谈等 | 结构大纲、核心观点、时间线、金句、内容地图 |

图表数据必须来自字幕统计或字幕明确说出的年份，不编造。所有时间点可点击跳回原视频对应秒数。

## 目录结构

```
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

## 上传 GitHub

本目录已 `git init`，只需提交并推送：

```bash
# 1. 提交（在 skill 目录内）
git add .
git commit -m "Initial commit: video-speed-read skill"

# 2. 在 GitHub 网页新建空仓库（不要勾选 README/License，本地已有）

# 3. 关联并推送
git remote add origin https://github.com/<你的用户名>/video-speed-read.git
git branch -M main
git push -u origin main
```

上传前检查：

```bash
# 确认没有 Key / Cookie 泄漏（应无输出）
grep -r "dx_\|SESSDATA=" . --exclude-dir=.git

# 确认只有预期文件
git status --short
```

如果 `git commit` 提示缺少身份，先设置：

```bash
git config --global user.name "你的GitHub用户名"
git config --global user.email "你的邮箱"
```

## License

MIT
