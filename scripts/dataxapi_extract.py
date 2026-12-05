#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dataxapi_extract.py — 抖音 / 小红书视频链接 → 结构化素材包（走 DataXAPI）

用 DataXAPI 的 transcript 接口拿字幕与元数据，输出统一素材包结构，供宿主
Agent 组装报告。Key 只从环境变量读取，绝不写进代码或日志。

用法（Windows PowerShell）：
    $env:DATAXAPI_API_KEY="dx_你的Key"
    python dataxapi_extract.py "抖音分享口令或链接" --out
    python dataxapi_extract.py "链接" --out --text
    python dataxapi_extract.py "链接" --out --platform xiaohongshu

用法（Git Bash / macOS / Linux）：
    export DATAXAPI_API_KEY="dx_你的Key"
    python dataxapi_extract.py "抖音分享口令或链接" --out
    python dataxapi_extract.py "链接" --out --text > pack.json

环境变量：
    DATAXAPI_API_KEY   （必填）DataXAPI Key
    DATAXAPI_ENDPOINT  （可选）MCP 端点，默认 https://api.dataxapi.com/mcp
    DATAXAPI_MAX_PRICE （可选）单次调用价格上限，默认 0.10 美元

输出素材包字段（与 video_extract.py 对齐）：
    source / platform / title / author / url / duration / cover_url /
    subtitle_kind / subtitle_source / subtitle[] / stats / raw

关键行为：
  - 长视频（>5分钟）返回异步 job，脚本自动轮询直到完成（首次不扣费）
  - 轮询上限按视频时长动态计算，默认最长等 25 分钟
  - 结果被截断到 20KB 时自动用 read_more 拼接完整 JSON
  - ext.source 标明 platform_subtitle（平台字幕）或 speech_recognition（AI 转写）
  - 接受平台字幕与 AI 转写两种来源；两者都没有时报错退出，不下载视频、不做本地 ASR
  - --out 时 Python 自己拼 output/<平台>-<ID>-<日期>/ 目录并写 pack.json
  - transcript 无 cover 时，按需调 douyin.videos.media.get 补封面（$0.002/次）
"""
import argparse, datetime, json, os, re, sys, time, urllib.request, urllib.error

DEFAULT_ENDPOINT = "https://api.dataxapi.com/mcp"
DEFAULT_MAX_PRICE = "0.10"
# 默认输出根目录：本项目工作区（可用 --out-dir 覆盖）
DEFAULT_OUT_ROOT = r"E:\Workbuddy工作空间\video-speed-read\output"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36"


def die(msg):
    raise SystemExit("[错误] " + msg)


def info(msg):
    print("[信息] " + msg, file=sys.stderr)


class DataXAPI:
    def __init__(self, key, endpoint=DEFAULT_ENDPOINT):
        if not key or not key.strip():
            die("请先设置环境变量 DATAXAPI_API_KEY。注册：https://dataxapi.com")
        self.key = key.strip()
        self.endpoint = endpoint
        self._id = 0

    def rpc(self, name, arguments):
        """调用 MCP 工具，返回 content[0].text 字符串。"""
        self._id += 1
        body = json.dumps({
            "jsonrpc": "2.0", "id": self._id, "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }).encode("utf-8")
        req = urllib.request.Request(self.endpoint, data=body, headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": "Bearer " + self.key,
            "User-Agent": UA,
        })
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")[:200]
            die(f"DataXAPI HTTP {e.code}：{detail}（检查 Key 是否有效）")
        except urllib.error.URLError as e:
            die(f"DataXAPI 网络请求失败：{e.reason}")
        if "error" in data:
            die(f"DataXAPI 返回错误：{json.dumps(data['error'], ensure_ascii=False)[:300]}")
        try:
            return data["result"]["content"][0]["text"]
        except (KeyError, IndexError, TypeError):
            die(f"DataXAPI 返回结构异常：{str(data)[:300]}")

    def balance(self):
        return self.rpc("account", {"what": "balance"})

    def cover_url(self, platform, identifier):
        """transcript 未返回封面时按需取封面（$0.002/次，不下载视频）。
        返回封面 URL，失败返回空串（不阻断报告）。"""
        if platform != "douyin":
            # 小红书的 media 能力未确认，不擅自调用
            return ""
        args = {"capability": "douyin.videos.media.get", "view": "compact"}
        if re.fullmatch(r"\d{8,}", str(identifier).strip()):
            args["id"] = str(identifier).strip()
        else:
            args["url"] = identifier
        try:
            text = self.rpc("call", args)
            s = text.find("{")
            if s < 0:
                return ""
            obj = json.loads(text[s:text.rfind("}") + 1])
            for f in (obj.get("files") or []):
                if f.get("kind") == "cover" and f.get("url"):
                    info("已从 media.get 补到封面（$0.002）")
                    return str(f["url"])
        except Exception as e:
            info(f"补封面失败，报告将无封面：{e}")
        return ""

    def read_more(self, result_id, view="full"):
        """取回被截断的结果（不扣费）。返回拼接后的完整 JSON 字符串。"""
        frags, offset = [], None
        for _ in range(80):
            args = {"result_id": result_id, "view": view}
            if offset is not None:
                args["offset"] = offset
            text = self.rpc("read_more", args)
            # 每段格式：说明行\n数据碎片；跳过 Result/余额 开头的说明行
            data_lines = [ln for ln in text.split("\n")
                          if not ln.startswith("Result ") and not ln.startswith("余额")]
            frags.append("\n".join(data_lines))
            m = re.search(r'"offset":(\d+)', text)
            if "This is the last part" in text or not m:
                break
            offset = int(m.group(1))
        merged = "".join(frags)
        try:
            json.loads(merged)
        except json.JSONDecodeError:
            die("read_more 拼接结果不是合法 JSON，请重试或联系 API 方")
        return merged

    def transcript(self, platform, identifier, max_price=DEFAULT_MAX_PRICE, view="full"):
        """取字幕。identifier 支持视频 ID 或完整分享链接/口令。"""
        cap = f"{platform}.videos.transcript.get"
        args = {"capability": cap, "view": view, "max_price": max_price}
        # 分享口令/链接用 url 字段；纯数字 ID 用 id 字段
        if re.fullmatch(r"\d{8,}", str(identifier).strip()):
            args["id"] = str(identifier).strip()
        else:
            args["url"] = identifier

        text = self.rpc("call", args)
        info(f"首次调用返回 {len(text)} 字符")

        # 异步任务：首次返回 job + retry_after_seconds，不扣费
        job_m = re.search(r'"job"\s*:\s*"([^"]+)"', text)
        if job_m and ("processing" in text or "pending" in text):
            job = job_m.group(1)
            # 轮询上限默认 60 次（原 30 次对 1 小时视频偏紧）。
            # 每次 sleep 取 retry_after_seconds（封顶 60s），60 次 ≈ 最长 60 分钟，足够长视频。
            # 可用 DATAXAPI_MAX_POLLS 覆盖。
            max_attempts = int(os.environ.get("DATAXAPI_MAX_POLLS", "60"))
            info(f"长视频异步任务：{job}，开始轮询（首次未扣费，上限 {max_attempts} 次）")
            for attempt in range(max_attempts):
                wait_m = re.search(r'retry_after_seconds"?\s*:\s*(\d+)', text)
                wait = int(wait_m.group(1)) if wait_m else 20
                info(f"等待 {wait}s 后轮询（第 {attempt + 1}/{max_attempts} 次）")
                time.sleep(min(wait, 60))
                poll_args = {"capability": cap, "job": job, "view": view, "max_price": max_price}
                text = self.rpc("call", poll_args)
                info(f"轮询返回 {len(text)} 字符")
                if '"status":"done"' in text or '"status": "done"' in text or "This is the last part" in text:
                    break
                if "processing" not in text and "pending" not in text:
                    break
            else:
                die(f"异步任务轮询超时（{max_attempts} 次），请稍后用同一链接重试；下一条相同链接一般已缓存，重试不会再扣费")

        # 截断处理：找 result_id 并拼接
        rid_m = re.search(r'"result_id"\s*:\s*"([^"]+)"', text)
        if "Cut to fit" in text or "read_more" in text:
            if not rid_m:
                die("结果被截断但找不到 result_id，无法取回完整数据")
            info(f"结果被截断，用 read_more 拼接（result_id={rid_m.group(1)[:8]}...）")
            text = self.read_more(rid_m.group(1), view)

        # 提取 JSON：优先从第一个 { 开始，做括号配对截取
        start = text.find("{")
        if start < 0:
            die("返回内容里找不到 JSON 数据：" + text[:200])
        depth, end, instr, esc = 0, None, False, False
        for i, ch in enumerate(text[start:], start):
            if instr:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    instr = False
            else:
                if ch == '"':
                    instr = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
        if not end:
            die("返回 JSON 不完整（括号未闭合）")
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError as e:
            die(f"JSON 解析失败：{e}（片段长度 {end - start}）")


def normalize(data, platform):
    """把 DataXAPI 原始返回归一成 skill 统一素材包。"""
    post = data.get("post") or {}
    ext = data.get("ext") or {}
    author = post.get("author") or {}
    metrics = post.get("metrics") or {}
    segs = data.get("segments") or []
    source = ext.get("source") or "unknown"
    subtitle = [
        {"start": round(float(s.get("start", 0)), 2),
         "end": round(float(s.get("end", 0)), 2),
         "text": str(s.get("text", "")).strip()}
        for s in segs if str(s.get("text", "")).strip()
    ]
    covers = post.get("covers")
    cover = post.get("cover") or ""
    if not cover and isinstance(covers, list) and covers:
        cover = covers[0] or ""
    return {
        "source": "dataxapi",
        "platform": platform,
        "post_id": data.get("post_id"),
        "title": post.get("title") or "",
        "desc": post.get("text") or "",
        "author": author.get("name") if isinstance(author, dict) else str(author or ""),
        "url": post.get("url") or "",
        "duration": round(float(data.get("duration") or post.get("duration") or 0), 2),
        "published_at": post.get("published_at"),
        "cover_url": cover,
        "subtitle_kind": "ai" if source == "speech_recognition" else "human",
        "subtitle_source": source,  # platform_subtitle / speech_recognition
        "has_platform_subtitle": source == "platform_subtitle",
        "subtitle": subtitle,
        "srt": ext.get("srt") or "",
        "stats": {k: metrics.get(k) for k in ("likes", "comments", "shares", "plays", "collects") if k in metrics},
        "charge": data.get("charge"),
    }


def main():
    ap = argparse.ArgumentParser(description="抖音/小红书链接 → 字幕素材包（DataXAPI）")
    ap.add_argument("url", help="视频链接或完整分享口令")
    ap.add_argument("--platform", choices=["douyin", "xiaohongshu"], default="douyin")
    ap.add_argument("--text", action="store_true", help="只输出纯文本字幕")
    ap.add_argument("--max-price", default=DEFAULT_MAX_PRICE, help="单次调用价格上限（美元）")
    ap.add_argument("--only-platform-subtitle", action="store_true",
                    help="严格模式：只接受平台字幕，AI 转写则报错退出")
    ap.add_argument("--balance", action="store_true", help="只查余额（不扣费）")
    ap.add_argument("--out", action="store_true",
                    help="落盘到 output/<平台>-<视频ID>-<日期>/pack.json（默认输出到 stdout）")
    ap.add_argument("--out-dir", default=DEFAULT_OUT_ROOT,
                    help=f"--out 的根目录（默认 {DEFAULT_OUT_ROOT}）")
    args = ap.parse_args()

    key = os.environ.get("DATAXAPI_API_KEY", "").strip()
    endpoint = os.environ.get("DATAXAPI_ENDPOINT", DEFAULT_ENDPOINT).strip()
    api = DataXAPI(key, endpoint)

    if args.balance:
        print(api.balance())
        return

    raw = api.transcript(args.platform, args.url, args.max_price)
    pack = normalize(raw, args.platform)

    if not pack["subtitle"]:
        die("该视频既无平台字幕、也无 AI 转写结果，跳过（不下载视频、不做本地 ASR、不编造字幕）")
    if args.only_platform_subtitle and not pack["has_platform_subtitle"]:
        die(f"严格模式：本次来源为 {pack['subtitle_source']}（AI 转写，非平台字幕），已跳过。"
            f"降级办法：去掉 --only-platform-subtitle 重跑，即可接受 AI 转写结果"
            f"（专名/数字可能有误，报告里需标注来源）")

    info(f"{pack['title']} | {pack['author']} | {pack['duration']}s | "
         f"{len(pack['subtitle'])} 句 | 来源 {pack['subtitle_source']}")

    # 封面按需补：transcript 没返回时才调 media.get（$0.002/次）
    if not pack.get("cover_url"):
        cover = api.cover_url(args.platform, args.url)
        if cover:
            pack["cover_url"] = cover

    if args.text:
        sys.stdout.write("\n".join(x["text"] for x in pack["subtitle"]) + "\n")
        return

    payload = json.dumps(pack, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        vid = str(pack.get("post_id") or "unknown")
        day = datetime.date.today().strftime("%Y%m%d")
        out_dir = os.path.join(args.out_dir, f"{args.platform}-{vid}-{day}")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "pack.json")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(payload)
        info(f"素材已落盘：{out_path}")
        print(out_path)
    else:
        sys.stdout.write(payload)


if __name__ == "__main__":
    main()
