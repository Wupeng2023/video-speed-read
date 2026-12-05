# DataXAPI 接入说明（抖音 / 小红书字幕）

B站字幕走官方 API（免费，见 `video_extract.py`）。抖音和小红书的内容接口有签名校验，自己逆向不划算，本 skill 走 **DataXAPI** 的 transcript 接口拿字幕。

## 为什么用它

| 平台 | 接口 | 价格 | 返回 |
|---|---|---|---|
| 抖音 | `douyin.videos.transcript.get` | $0.0020/次 + AI 识别 $0.0038/分钟 | 全文 + 逐句时间戳 + SRT + 元数据 |
| 小红书 | `xiaohongshu.videos.transcript.get` | $0.0200/次 | 同上 |
| B站 | `bilibili.videos.transcript.get` | $0.0040/次 | 同上（但 B站有免费方案，不必用） |

对比过 xiaoapis：它要音视频公网直链、只返回整段 `resultText` 无时间戳、要实名认证——不适合本 skill（时间戳跳转是核心交互）。

## 一次性配置

1. 注册 https://dataxapi.com（邮箱即可，不绑卡）
2. 建一把 API Key，建议设花费上限
3. 设环境变量，**不要写进代码或提交到仓库**：

```bash
export DATAXAPI_API_KEY="dx_你的Key"              # Git Bash / macOS / Linux
$env:DATAXAPI_API_KEY="dx_你的Key"                 # Windows PowerShell
```

可选：`DATAXAPI_ENDPOINT`（默认 `https://api.dataxapi.com/mcp`）、`DATAXAPI_MAX_PRICE`（默认 `0.10` 美元）。

## 调用

```bash
# 只查余额（不扣费）
python scripts/dataxapi_extract.py "任意链接" --balance

# 抖音：直接粘完整分享口令（链接和口令都能识别），--out 自动落盘到固定目录
python scripts/dataxapi_extract.py "8.72 :7pm ... https://v.douyin.com/xxx/ 复制此链接..." --out

# 小红书
python scripts/dataxapi_extract.py "小红书链接" --platform xiaohongshu --out

# 自定义输出根目录
python scripts/dataxapi_extract.py "链接" --out --out-dir "D:\my\output"

# 可选严格模式：只接受平台字幕，AI 转写直接跳过（会让多数抖音口播视频被跳过，普通任务别加）
python scripts/dataxapi_extract.py "链接" --out --only-platform-subtitle
```

以上命令在 PowerShell / Git Bash / macOS / Linux 通用。`--out` 默认根目录 `E:\Workbuddy工作空间\video-speed-read\output`，stdout 打印 `pack.json` 绝对路径。不加 `--out` 则 JSON 输出到 stdout。

**失败降级**：`--only-platform-subtitle` 报「AI 转写已跳过」时，去掉该参数重跑即可接受转写；`异步任务轮询超时` 时用同一链接重跑或设 `DATAXAPI_MAX_POLLS=120`（默认 60 次）。

## 返回归一后的素材包

与 `video_extract.py` 对齐：`source`(dataxapi) / `platform` / `title` / `author` / `url` / `duration` / `cover_url` / `subtitle[]`(start/end/text) / `srt` / `stats` / `subtitle_source` / `has_platform_subtitle` / `subtitle_kind`。

`subtitle_source` 两种值：
- `platform_subtitle` —— 平台自带字幕（不加钱）
- `speech_recognition` —— AI 语音识别转写（按分钟计费）

`subtitle_kind` 为 `ai` 时，专名、数字错误率高，报告里要提示并尽量按视频标题/简介校正。

## 实测踩过的坑（脚本已处理）

1. **长视频异步**：首次调用返回 `processing` + `job` + `retry_after_seconds`，**首次不扣费**；脚本自动等待并轮询到 `done` 才继续。实测 12 分钟视频等约 2.5 分钟，扣 $0.0514。
2. **结果截断**：单次返回被截到 20KB，需多次 `read_more`（**不扣费**）取回。每段是「说明行 + 换行 + JSON 碎片」，要跳过 `Result`/`余额` 开头的行，把数据行按顺序拼接再 `json.loads`。
3. **MCP header 问题**：在 WorkBuddy 里把 DataXAPI 配成 MCP 连接器后，`describe` 免费工具能用，但 `account`/`call` 报 **HTTP 401**（连接没带 Authorization header）。本脚本用原生 HTTP 请求带 `Bearer` 头绕过，稳定可用。
4. **图片限制与按需补封面**：`transcript` 接口**不返回封面和关键帧**（实测 `cover_url` 为空）。脚本在 transcript 无封面时**自动补调一次** `douyin.videos.media.get`（$0.0020/次）取 `files[kind=cover].url`，已返回封面则不重复调用；补不到也不阻断报告。小红书的 media 能力未确认，不自动调用。B站仍用 `videoshot` 雪碧图方案。
5. **字幕口径**：抖音口播类视频大量没有平台字幕，DataXAPI 会返回 `speech_recognition`（AI 转写，按分钟计费），这是**默认且正常**的路径。`--only-platform-subtitle` 会让大半链接被跳过，普通任务不要加。AI 转写专名/数字有误识风险，报告须标注来源并尽量校正。
6. **异步轮询上限**：默认 60 次（原 30 次对 1 小时视频偏紧），每次等待取 `retry_after_seconds`（封顶 60s）。超长视频可设环境变量 `DATAXAPI_MAX_POLLS=120`。首次调用和轮询均不扣费，只有拿到结果时才计费。

## 隐私

字幕内容与字幕里的用户名会被发送到 DataXAPI 处理。公开视频无妨；处理私有/敏感内容前先确认合规性。Key 只从环境变量读取，脚本不会把它写进素材包或日志。
